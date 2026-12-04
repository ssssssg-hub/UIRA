// 서버 API 요청 도우미.

// JSON 요청. 실패하면 서버의 detail 문구로 Error를 던진다(error.status, error.detail도 담는다).
// 쓰기 요청은 서버 보안 규칙에 맞춰 항상 JSON 본문을 보낸다.
export async function request(path, { method = 'GET', body } = {}) {
  const init = { method };
  if (method !== 'GET') {
    init.headers = { 'Content-Type': 'application/json' };
    init.body = JSON.stringify(body ?? {});
  }
  const response = await fetch(path.startsWith('/api') ? path : '/api' + path, init);
  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }
  if (!response.ok) {
    const error = new Error(errorMessage(data, '요청을 처리하지 못했습니다.'));
    error.status = response.status;
    error.detail = data?.detail;
    throw error;
  }
  return data;
}

// 서버 오류 응답에서 보여 줄 문구를 꺼낸다.
export function errorMessage(data, fallback) {
  if (typeof data?.detail === 'string') return data.detail;
  return data?.detail?.message ?? fallback;
}

// 이슈를 바꾼 뒤 그 이슈가 보이는 모든 화면을 새로 불러온다(실시간 연결이 끊겨 있어도 내 화면은 바로 맞도록).
export function refreshIssueData(qc, issueId = null) {
  for (const key of ['issues', 'my-work', 'calendar', 'search'])
    qc.invalidateQueries({ queryKey: [key] });
  if (issueId != null) {
    for (const key of ['issue', 'activity', 'issue-labels']) {
      qc.invalidateQueries({ queryKey: [key, Number(issueId)] });
    }
  }
}
