// 주소 ↔ 화면.
//   /                      내 업무
//   /projects              프로젝트 목록 (?create=1 이면 만들기 창)
//   /projects/KEY[/보기]   프로젝트 화면(board·list·timeline·settings)
//   /calendar, /settings, /trash
//   /KEY-12                이슈 창(뒤에 보던 화면 위에 띄운다)

export const ISSUE_PATH = /^\/([A-Z][A-Z0-9]{1,9})-([1-9][0-9]{0,17})$/;
const PROJECT_KEY = /^[A-Z][A-Z0-9]{1,9}$/;
const PAGE_VIEWS = ['board', 'list', 'timeline', 'settings'];
const SIMPLE_PAGES = ['calendar', 'settings', 'trash'];

export function parseRoute(pathname, search = '') {
  const issue = pathname.match(ISSUE_PATH);
  if (issue) return { kind: 'issue', issueKey: `${issue[1]}-${issue[2]}`, key: issue[1] };
  const parts = pathname.split('/').filter(Boolean);
  if (!parts.length) return { kind: 'home' };
  if (parts[0] === 'projects') {
    if (parts[1] && PROJECT_KEY.test(parts[1])) {
      return {
        kind: 'project',
        key: parts[1],
        view: PAGE_VIEWS.includes(parts[2]) ? parts[2] : null,
      };
    }
    return { kind: 'projects', create: new URLSearchParams(search).has('create') };
  }
  if (SIMPLE_PAGES.includes(parts[0])) return { kind: parts[0] };
  return { kind: 'home' };
}

export function pathOf(route) {
  if (route.kind === 'project')
    return `/projects/${route.key}${route.view ? `/${route.view}` : ''}`;
  if (route.kind === 'projects') return '/projects';
  if (route.kind === 'home') return '/';
  return `/${route.kind}`;
}

export const projectRoute = key => ({ kind: 'project', key, view: null });
