// 프로젝트 정렬: 고정한 프로젝트를 내가 정한 순서로 먼저, 나머지는 이름순.
export function sortProjects(projects, prefs) {
  const pref = key => prefs?.find(p => p.key === key);
  return projects.slice().sort((a, b) => {
    const pa = pref(a.key);
    const pb = pref(b.key);
    const pinnedFirst = Number(pb?.pinned ?? false) - Number(pa?.pinned ?? false);
    if (pinnedFirst) return pinnedFirst;
    return pa?.pinned ? (pa.position ?? 0) - (pb?.position ?? 0) : a.name.localeCompare(b.name);
  });
}

// 프로젝트 화면의 보기. 주소의 마지막 부분과 같다.
export const PROJECT_VIEWS = ['board', 'list', 'timeline'];

export const lastViewOf = (prefs, key) => {
  const view = prefs?.find(p => p.key === key)?.last_view;
  return PROJECT_VIEWS.includes(view) ? view : 'board';
};
