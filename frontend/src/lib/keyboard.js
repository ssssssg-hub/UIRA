// 한글 입력(IME) 조합 중에 누른 키인지. 조합을 끝내는 Enter로 저장·검색이 먼저 실행되지 않게 한다.
// Safari는 조합이 끝난 뒤에 Enter keydown을 전달해 isComposing이 이미 false이므로 keyCode 229도 함께 본다.
export function isComposing(event) {
  const native = event.nativeEvent ?? event;
  return native.isComposing || native.keyCode === 229;
}
