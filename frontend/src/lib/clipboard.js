// 글을 클립보드에 복사한다. 성공하면 true.
//
// navigator.clipboard는 https나 localhost에서만 있다. 사내 서버는 http://IP로 열리므로
// 그때는 숨긴 입력란을 골라 document.execCommand('copy')로 복사한다(오래된 방식이지만 유일한 방법).
export async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    return copyWithSelection(text);
  }
}

function copyWithSelection(text) {
  const field = document.createElement('textarea');
  field.value = text;
  field.setAttribute('readonly', '');
  field.style.position = 'fixed';
  field.style.opacity = '0';
  document.body.append(field);
  field.select();
  try {
    return document.execCommand('copy');
  } catch {
    return false;
  } finally {
    field.remove();
  }
}
