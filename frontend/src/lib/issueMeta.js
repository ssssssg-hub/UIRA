// 이슈 유형·우선순위·상태 분류의 이름과 순서.

export const TYPES = [
  { value: 'epic', label: '에픽' },
  { value: 'task', label: '작업' },
  { value: 'bug', label: '버그' },
  { value: 'subtask', label: '하위 작업' },
];

export const typeLabel = type => TYPES.find(t => t.value === type)?.label ?? type;

export const PRIORITIES = [
  { value: 'highest', label: '가장 높음' },
  { value: 'high', label: '높음' },
  { value: 'medium', label: '보통' },
  { value: 'low', label: '낮음' },
  { value: 'lowest', label: '가장 낮음' },
];

export const priorityLabel = priority =>
  PRIORITIES.find(p => p.value === priority)?.label ?? priority;

// 상태 분류 → 배지 색 이름
export const toneOf = category =>
  category === 'done' ? 'done' : category === 'in_progress' ? 'progress' : 'todo';

// 이슈 창의 필드 이름(충돌 안내에 쓴다)
export const FIELD_NAMES = {
  title: '요약',
  description: '설명',
  priority: '우선순위',
  type: '유형',
  parent_id: '상위 항목',
  status_id: '상태',
  assignee_id: '담당자',
  start_date: '시작일',
  due_date: '기한',
};

// 이슈 번호 'KEY-12' 모양
export const ISSUE_KEY_PATTERN = /\b([A-Z][A-Z0-9]{1,9}-[1-9][0-9]*)\b/g;
