// 화면 이동과 이슈 창 열기·닫기. 브라우저 주소와 뒤로·앞으로 가기를 맞춘다.
//
// 이슈 창은 보던 화면(background) 위에 뜬다. 이슈 주소를 쌓은 만큼(pushedIssue) 닫을 때 되돌아간다.
import { useCallback, useEffect, useRef, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { request } from '../api/client';
import { ISSUE_PATH, parseRoute, pathOf, projectRoute } from './routes';

const currentRoute = () => parseRoute(location.pathname, location.search);

export default function useAppNavigation({ registered, setError, onNavigate }) {
  const qc = useQueryClient();
  const [route, setRoute] = useState(currentRoute);
  const [background, setBackground] = useState(() => {
    const initial = currentRoute();
    return initial.kind === 'issue' ? null : initial;
  });
  const [issueId, setIssueId] = useState(null);
  const pushedIssue = useRef(0); // 배경 화면 위에 쌓은 이슈 주소 기록 수

  const showPage = useCallback(next => {
    setRoute(next);
    if (next.kind !== 'issue') {
      setBackground(next);
      setIssueId(null);
      pushedIssue.current = 0;
    }
  }, []);

  const navigate = useCallback(
    (path, { replace = false } = {}) => {
      const [pathname, search = ''] = path.split('?');
      if (replace) history.replaceState({}, '', path);
      else history.pushState({}, '', path);
      showPage(parseRoute(pathname, search ? `?${search}` : ''));
      onNavigate?.();
    },
    [showPage, onNavigate],
  );

  // item: { id, project_key, number }
  const openIssue = useCallback(item => {
    if (!item?.id) return;
    const path = `/${item.project_key}-${item.number}`;
    if (location.pathname !== path) {
      history.pushState({}, '', path);
      pushedIssue.current += 1;
    }
    setRoute(parseRoute(path));
    setBackground(bg => bg ?? projectRoute(item.project_key));
    setIssueId(item.id);
  }, []);

  // id만 알 때: 불러 둔 이슈 목록에서 번호를 찾고, 없으면 서버에 묻는다
  const openIssueById = useCallback(
    async id => {
      for (const [queryKey, data] of qc.getQueriesData({ queryKey: ['issues'] })) {
        const found =
          Array.isArray(data) && typeof queryKey[1] === 'string'
            ? data.find(i => i.id === id)
            : null;
        if (found) {
          openIssue({ id, project_key: queryKey[1], number: found.number });
          return;
        }
      }
      try {
        const issue = await request(`/issues/${id}`);
        openIssue({ id, project_key: issue.project_key, number: issue.number });
      } catch (e) {
        setError(e.message);
      }
    },
    [openIssue, qc, setError],
  );

  const closeIssue = useCallback(() => {
    setIssueId(null);
    const depth = pushedIssue.current;
    if (depth > 0) {
      pushedIssue.current = 0;
      history.go(-depth);
      return;
    }
    // 이슈 주소로 바로 들어온 경우: 그 프로젝트 화면으로
    const bg = background ?? (route.key ? projectRoute(route.key) : { kind: 'home' });
    navigate(pathOf(bg));
  }, [background, route.key, navigate]);

  // 뒤로·앞으로 가기와 이슈 주소 직접 열기
  useEffect(() => {
    if (!registered) return;
    let current = true;
    async function sync() {
      const next = currentRoute();
      if (next.kind !== 'issue') {
        showPage(next);
        return;
      }
      setRoute(next);
      pushedIssue.current = Math.max(0, pushedIssue.current - 1);
      try {
        const result = await request(`/issue-key/${next.issueKey}`);
        if (!current) return;
        setBackground(bg => bg ?? projectRoute(result.project_key));
        setIssueId(result.id);
      } catch (e) {
        if (current) {
          setError(`${next.issueKey}: ${e.message}`);
          setBackground(bg => bg ?? projectRoute(next.key));
        }
      }
    }
    sync();
    window.addEventListener('popstate', sync);
    return () => {
      current = false;
      window.removeEventListener('popstate', sync);
    };
  }, [registered]);

  // 본문 안의 내부 링크(이슈 번호 자동 링크 등)는 새로고침 없이 이동한다
  useEffect(() => {
    function click(e) {
      if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey)
        return;
      const anchor = e.target.closest?.('a[href]');
      if (!anchor || anchor.target || anchor.hasAttribute('download')) return;
      const url = new URL(anchor.href, location.href);
      if (url.origin !== location.origin || url.pathname.startsWith('/api/')) return;
      e.preventDefault();
      const issue = url.pathname.match(ISSUE_PATH);
      if (issue) {
        request(`/issue-key/${issue[1]}-${issue[2]}`).then(
          r => openIssue({ id: r.id, project_key: r.project_key, number: Number(issue[2]) }),
          err => setError(err.message),
        );
      } else navigate(url.pathname + url.search);
    }
    document.addEventListener('click', click);
    return () => document.removeEventListener('click', click);
  }, [navigate, openIssue, setError]);

  // 이슈 창이 열려 있으면 그 뒤의 화면
  const page = route.kind === 'issue' ? background : route;
  return { route, page, issueId, navigate, openIssue, openIssueById, closeIssue };
}
