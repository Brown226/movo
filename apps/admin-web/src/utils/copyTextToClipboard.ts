/**
 * 兼容内网 HTTP（非安全上下文，`navigator.clipboard` 不可用）的剪贴板复制工具。
 * 返回是否复制成功，永不抛出未捕获异常。
 */
export async function copyText(value: string): Promise<boolean> {
  if (typeof window !== 'undefined' && window.isSecureContext && typeof navigator !== 'undefined' && navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(value);
      return true;
    } catch {
      // 安全上下文复制被拒（如剪贴板权限未授予）时继续尝试选区回退。
    }
  }

  if (typeof document === 'undefined' || !document.body) return false;
  const field = document.createElement('textarea');
  field.value = value;
  field.setAttribute('readonly', '');
  field.setAttribute('aria-hidden', 'true');
  field.style.position = 'fixed';
  field.style.left = '-9999px';
  field.style.top = '0';
  field.style.opacity = '0';
  document.body.appendChild(field);
  const active = document.activeElement as HTMLElement | null;
  try {
    field.focus();
    field.select();
    if (typeof field.setSelectionRange === 'function') field.setSelectionRange(0, field.value.length);
    return document.execCommand('copy');
  } catch {
    return false;
  } finally {
    field.remove();
    if (active && typeof active.focus === 'function') active.focus();
  }
}
