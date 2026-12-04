// 브라우저 저장소(localStorage). 사생활 보호 모드 등에서는 막힐 수 있으므로 실패해도 화면은 계속 동작한다.
// 시뮬레이션 모드에서는 키 앞에 'sim:'을 붙여, 연습 중 쓴 임시 글·필터가 실제 화면에 섞이지 않게 한다.

let namespace = '';

export function setStorageNamespace(value) {
  namespace = value;
}

export function readLocal(key, fallback = null) {
  try {
    return localStorage.getItem(namespace + key) ?? fallback;
  } catch {
    return fallback;
  }
}

// 저장에 성공하면 true
export function writeLocal(key, value) {
  try {
    localStorage.setItem(namespace + key, value);
    return true;
  } catch {
    return false;
  }
}

export function removeLocal(key) {
  try {
    localStorage.removeItem(namespace + key);
    return true;
  } catch {
    return false;
  }
}

export function readLocalJson(key, fallback = null) {
  try {
    return JSON.parse(localStorage.getItem(namespace + key)) ?? fallback;
  } catch {
    return fallback;
  }
}
