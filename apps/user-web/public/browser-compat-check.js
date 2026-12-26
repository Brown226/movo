/* 华数智能平台浏览器内核兼容检测（纯 ES5，在 <head> 同步执行）。
 * IE / IE 兼容模式（Trident）或缺少 Proxy 的旧内核无法运行 Vue 3，必须立即拦截并给出切换极速内核指引。
 */
(function () {
  var isIE = !!document.documentMode || /Trident\/|MSIE /.test(navigator.userAgent);
  var lacksModern = typeof window.Proxy === 'undefined' || typeof window.Symbol === 'undefined' || !window.Promise;
  if (!isIE && !lacksModern) {
    return;
  }

  var html =
    '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>请切换至极速模式访问</title></head>' +
    '<body style="margin:0;padding:40px 20px;font-family:\'Microsoft YaHei\',Arial,sans-serif;background:#f4f6fa;color:#1f2937;">' +
    '<div style="max-width:680px;margin:40px auto;background:#fff;border:1px solid #e5e7eb;border-radius:10px;padding:32px;line-height:1.8;box-shadow:0 4px 16px rgba(0,0,0,0.06);">' +
    '<h2 style="margin:0 0 16px;color:#1d4ed8;">当前浏览器使用的是 IE 兼容内核，暂不支持本平台</h2>' +
    '<p style="font-size:15px;">本平台基于 Vue 3 构建，无法在 IE 8–11 或双核浏览器的「IE 兼容模式」下运行（Windows 7 同样可以使用极速内核正常访问）。</p>' +
    '<h3 style="margin:20px 0 8px;font-size:16px;">解决方法（任选其一）</h3>' +
    '<ol style="padding-left:22px;margin:0;font-size:14px;">' +
    '<li style="margin-bottom:8px;"><strong>360 / 搜狗等双核浏览器：</strong>点击地址栏右侧的「e」（IE）图标，在弹出的菜单中选择<strong>「极速模式」（Chrome 内核）</strong>，然后刷新本页。</li>' +
    '<li style="margin-bottom:8px;"><strong>使用 Chromium 极速内核浏览器：</strong>推荐安装 Chrome / Edge 109（支持 Windows 7 的最高版本）或更新版本，通过「http://' +
    (window.location.host || '') +
    '/」重新打开本平台。</li>' +
    '</ol>' +
    '<p style="margin-top:24px;color:#6b7280;font-size:13px;">若切换极速模式后仍看到本提示，请联系本单位信息化管理员协助处理。</p>' +
    '</div></body></html>';

  // 同步替换当前文档内容（脚本为 <head> 内同步阻塞脚本，document.open/write/close 立即生效）。
  try {
    document.open('text/html', 'replace');
    document.write(html);
    document.close();
  } catch (e) {
    // 兜底：若 document.open 被浏览器拒绝，直接清空根节点并写入纯 DOM。
    try {
      var root = document.createElement('div');
      root.innerHTML = '<h2 style="padding:24px;color:#1d4ed8;">请切换至极速模式（Chrome 内核）访问本平台</h2>';
      if (document.body) {
        document.body.innerHTML = '';
        document.body.appendChild(root);
      }
    } catch (_ignored) {}
  }
  // 阻止后续资源（如应用入口模块）继续下载执行。
  if (typeof window.stop === 'function') {
    try { window.stop(); } catch (_ignored2) {}
  }
})();
