"""
工程桌面版本机业务链路联调验证脚本（用随包便携 Python 运行）。

用法：
  <python-runtime>/python.exe verify-local-business.py [--skip-cad] [--report <out.json>]

验证项：
1. Office 计算书生成：标题 + 参数表 + latex2mathml 解析 + 原生 OMML 公式节点写入与重新读回校验。
2. AutoCAD 本机连接（若未指定 --skip-cad）：通过 pywin32 COM 连接或拉起 AutoCAD，在测试文档画一条 Line 并读回长度；
   清理测试图元，若为本测试新拉起的实例则关闭文档（不保存）并退出应用，进程残留兜底只清理差集 PID。
"""
import argparse
import json
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path


def list_acad_pids():
    try:
        r = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq acad.exe', '/FO', 'CSV', '/NH'],
                           capture_output=True, text=True, timeout=6)
        pids = []
        for line in r.stdout.splitlines():
            parts = line.strip().strip('"').split('","')
            if len(parts) >= 2 and parts[0].lower() == 'acad.exe' and parts[1].isdigit():
                pids.append(int(parts[1]))
        return pids
    except Exception:
        return []


def run_office_check():
    import docx
    from lxml import etree
    import latex2mathml.converter as conv

    out_dir = Path(tempfile.mkdtemp(prefix="eng-calc-book-"))
    doc = docx.Document()
    doc.add_heading("结构构件承载力验算计算书（联调测试）", 0)
    doc.add_paragraph("本文件由工程桌面端内置便携 Python 自动生成，验证 Word 原生公式与表格链路。")

    table = doc.add_table(rows=2, cols=3)
    table.style = "Table Grid"
    for i, h in enumerate(["构件编号", "截面尺寸(mm)", "轴力设计值(kN)"]):
        table.rows[0].cells[i].text = h
    for i, v in enumerate(["KL-1", "300x600", "485.0"]):
        table.rows[1].cells[i].text = v

    M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
    mathml_text = conv.convert(r"N = \frac{\sigma \cdot A}{1 + \lambda}")
    assert "<math" in mathml_text

    omml = etree.Element(f"{{{M_NS}}}oMathPara")
    omath = etree.SubElement(omml, f"{{{M_NS}}}oMath")
    mr = etree.SubElement(omath, f"{{{M_NS}}}r")
    mt = etree.SubElement(mr, f"{{{M_NS}}}t")
    mt.text = "N = (σ·A) / (1 + λ)"
    p = doc.add_paragraph("承载力校核公式：")
    p._p.append(omml)

    out_file = out_dir / "calc_book_test.docx"
    doc.save(str(out_file))

    reopened = docx.Document(str(out_file))
    with zipfile.ZipFile(out_file) as z:
        xml_bytes = z.read("word/document.xml")
    assert b"oMath" in xml_bytes
    assert len(reopened.tables) == 1 and reopened.tables[0].rows[1].cells[1].text == "300x600"

    return {
        "ok": True,
        "docx_path": str(out_file),
        "docx_size_bytes": out_file.stat().st_size,
        "table_cells_verified": reopened.tables[0].rows[1].cells[0].text,
        "omml_present": True,
        "mathml_generated_chars": len(mathml_text),
    }


CAD_WORKER_CODE = r"""
import json, sys, time
import win32com.client
import pythoncom

started_new = False
app = None
doc = None
try:
    pythoncom.CoInitialize()
    t0 = time.time()
    try:
        app = win32com.client.GetActiveObject("AutoCAD.Application")
    except Exception:
        app = win32com.client.Dispatch("AutoCAD.Application")
        started_new = True
    elapsed_attach = time.time() - t0
    deadline = time.time() + 30
    doc = None
    last_err = None
    while time.time() < deadline:
        try:
            doc = app.ActiveDocument
            if doc is not None:
                _ = doc.Name
                break
        except Exception as e:
            last_err = str(e)
        time.sleep(1.0)
    if doc is None:
        raise RuntimeError("ActiveDocument not ready: " + str(last_err))
    doc_name = doc.Name
    line = doc.ModelSpace.AddLine((0.0, 0.0, 0.0), (300.0, 400.0, 0.0))
    length = float(line.Length)
    print("CAD_JSON=" + json.dumps({"ok": True, "attach_seconds": round(elapsed_attach, 2), "started_new": started_new, "doc_name": doc_name, "line_length": length, "expected_length": 500.0}))
    sys.stdout.flush()
    try:
        line.Delete()
    except Exception:
        pass
    if started_new:
        try:
            doc.Close(False)
        except Exception:
            pass
        try:
            app.Quit()
        except Exception:
            pass
except Exception as e:
    try:
        if started_new and app is not None:
            app.Quit()
    except Exception:
        pass
    print("CAD_JSON=" + json.dumps({"ok": False, "started_new": started_new, "error": str(e)}))
    sys.stdout.flush()
"""


def run_cad_check(timeout_sec=55):
    before_pids = set(list_acad_pids())
    t_start = time.time()
    py_exe = sys.executable
    proc = subprocess.Popen([py_exe, '-I', '-B', '-X', 'utf8', '-u', '-c', CAD_WORKER_CODE],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        out_bytes, err_bytes = proc.communicate(timeout=timeout_sec)
        out, err = out_bytes.decode('utf-8', 'replace'), err_bytes.decode('utf-8', 'replace')
        timed_out = False
    except subprocess.TimeoutExpired:
        proc.kill()
        out_b, err_b = proc.communicate()
        out, err = out_b.decode('utf-8', 'replace'), err_b.decode('utf-8', 'replace')
        timed_out = True

    time.sleep(2)
    # 安全兜底：只结束本脚本运行期间新出现的 acad.exe PID（绝不动测试前已存在的进程）
    new_pids = [p for p in list_acad_pids() if p not in before_pids]
    for pid in new_pids:
        try:
            subprocess.run(['taskkill', '/PID', str(pid), '/T', '/F'], capture_output=True, timeout=5)
        except Exception:
            pass

    for line in out.splitlines():
        if line.startswith("CAD_JSON="):
            data = json.loads(line[len("CAD_JSON="):])
            data["wall_seconds"] = round(time.time() - t_start, 2)
            data["cleaned_new_pids"] = new_pids
            if data.get("ok") and abs(data["line_length"] - 500.0) > 0.01:
                data["ok"] = False
                data["error"] = "回读的 Line 长度不等于期望值 500"
            return data
    return {
        "ok": False,
        "timeout": timed_out,
        "error": "AutoCAD COM 在超时窗口内未完成建模调用（若弹出首次授权/隐私弹窗需人工先确认）",
        "wall_seconds": round(time.time() - t_start, 2),
        "cleaned_new_pids": new_pids,
        "stderr_tail": err[-300:],
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-cad", action="store_true")
    ap.add_argument("--report", default="")
    args = ap.parse_args()
    results = {"office": run_office_check()}
    if not args.skip_cad:
        results["autocad"] = run_cad_check()
    text = json.dumps(results, ensure_ascii=False, indent=2)
    if args.report:
        Path(args.report).write_text(text, encoding="utf-8")
    summary = {k: {kk: vv for kk, vv in v.items() if kk in ("ok", "docx_size_bytes", "line_length", "expected_length", "attach_seconds", "wall_seconds", "timeout", "error", "cleaned_new_pids")} for k, v in results.items()}
    print(json.dumps(summary, ensure_ascii=True, indent=2))
    sys.exit(0 if all(v.get("ok") for v in results.values()) else 1)
