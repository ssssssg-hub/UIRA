// 날짜·시간·크기 표시.

// 서버 시각에 시간대 표기가 없으면 UTC로 본다.
function parseServerTime(value) {
  if (!value) return null;
  const text = String(value);
  return new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(text) ? text : text.replace(' ', 'T') + 'Z');
}

export function formatDateTime(value) {
  const date = parseServerTime(value);
  if (!date || Number.isNaN(date.getTime())) return value ?? '';
  return date.toLocaleString('ko-KR', {
    year: 'numeric',
    month: 'long',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

const RELATIVE = new Intl.RelativeTimeFormat('ko', { numeric: 'always' });
const RELATIVE_STEPS = [
  ['minute', 60],
  ['hour', 3600],
  ['day', 86400],
];

// '방금 전', '5분 전', '3시간 전', '2일 전'. 일주일이 넘으면 날짜로 보여 준다.
export function relativeTime(value) {
  const date = parseServerTime(value);
  if (!date || Number.isNaN(date.getTime())) return value ?? '';
  const seconds = (Date.now() - date.getTime()) / 1000;
  if (seconds < 60) return '방금 전';
  if (seconds >= 86400 * 7) {
    return date.toLocaleDateString('ko-KR', { year: 'numeric', month: 'long', day: 'numeric' });
  }
  const [unit, size] = RELATIVE_STEPS.findLast(([, step]) => seconds >= step);
  return RELATIVE.format(-Math.floor(seconds / size), unit);
}

// 'YYYY-MM-DD' → '11월 20일'(올해) 또는 '2025년 11월 20일'
export function shortDate(day) {
  if (!day) return '';
  const [year, month, date] = day.split('-').map(Number);
  return year === new Date().getFullYear()
    ? `${month}월 ${date}일`
    : `${year}년 ${month}월 ${date}일`;
}

// 브라우저 기준 오늘 'YYYY-MM-DD'
export function todayString() {
  return localDateString(new Date());
}

export function localDateString(date) {
  const pad = n => String(n).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

export function fileSize(size) {
  if (size >= 1048576) return `${(size / 1048576).toFixed(1)} MB`;
  if (size >= 1024) return `${Math.round(size / 1024)} KB`;
  return `${size} B`;
}
