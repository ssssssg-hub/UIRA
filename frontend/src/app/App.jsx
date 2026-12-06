// 앱 뼈대: 접속자 확인 → 상단 내비게이션·사이드바·본문, 그 위에 이슈 창·만들기 창·사용법 안내.
import React, { useCallback, useState } from 'react';
import { Alert, Button, Group, Loader, Text } from '@mantine/core';
import { useMediaQuery } from '@mantine/hooks';
import { useQuery } from '@tanstack/react-query';
import { request } from '../api/client';
import { useUsers } from '../api/queries';
import CreateIssue from '../features/issues/CreateIssue';
import IssueDetail from '../features/issues/IssueDetail';
import { lastViewOf, sortProjects } from '../lib/projects';
import { setStorageNamespace } from '../lib/storage';
import MobileMenu from './nav/MobileMenu';
import ProjectSidebar from './nav/ProjectSidebar';
import TopNav from './nav/TopNav';
import PageContent from './PageContent';
import { SimulationBanner, SimulationButton } from './simulation';
import Tour from './tour/Tour';
import useAppNavigation from './useAppNavigation';
import {
  useCreateShortcut,
  useLocalFlag,
  useOpenLastProjectView,
  useRememberProjectView,
  useStartScreen,
  useThemeSetting,
} from './useAppEffects';
import useRealtime from './useRealtime';

// /api/me는 등록되지 않은 PC에도 403과 함께 IP를 알려 준다
async function fetchMe() {
  const response = await fetch('/api/me');
  const data = await response.json();
  if (response.status === 403) return data;
  if (!response.ok) throw Error();
  return data;
}

export default function App() {
  const mobile = useMediaQuery('(max-width: 48em)');
  const [isEditing, setIsEditing] = useState(false);
  const [createOpen, setCreateOpen] = useState(false);
  const [projectCreateOpen, setProjectCreateOpen] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useLocalFlag('tracker-sidebar-collapsed');
  const [error, setError] = useState('');
  const [tourOpen, setTourOpen] = useState(false);

  const me = useQuery({ queryKey: ['me'], retry: 1, queryFn: fetchMe });
  const registered = !!me.data?.registered;
  setStorageNamespace(me.data?.simulation ? 'sim:' : '');
  const projects = useQuery({
    queryKey: ['projects'],
    enabled: registered,
    queryFn: () => request('/projects'),
  });
  const settings = useQuery({
    queryKey: ['settings'],
    enabled: registered,
    queryFn: () => request('/me/settings'),
  });
  const prefs = useQuery({
    queryKey: ['project-prefs'],
    enabled: registered,
    queryFn: () => request('/me/project-prefs'),
  });
  const users = useUsers({ enabled: registered });

  const closeMobileMenu = useCallback(() => setMobileOpen(false), []);
  const { route, page, issueId, navigate, openIssue, openIssueById, closeIssue } = useAppNavigation(
    {
      registered,
      setError,
      onNavigate: closeMobileMenu,
    },
  );
  const currentProject =
    page?.kind === 'project' ? projects.data?.find(p => p.key === page.key) : null;
  // 이슈 주소를 바로 열었을 때 배경 프로젝트 화면은 마지막으로 본 보기로 보여 준다
  const pageView =
    page?.kind === 'project'
      ? (page.view ?? (route.kind === 'issue' ? lastViewOf(prefs.data, page.key) : null))
      : null;
  const realtime = useRealtime(registered, currentProject?.key ?? null, issueId, isEditing);

  useOpenLastProjectView(route, prefs.data, navigate);
  useRememberProjectView(page, prefs.data, currentProject);
  useThemeSetting(settings.data);
  useStartScreen({ settings: settings.data, projects: projects.data, page, route, navigate });
  useCreateShortcut(() => setCreateOpen(true));

  if (me.isPending) {
    return (
      <Group justify="center" p="xl">
        <Loader />
      </Group>
    );
  }
  if (me.isError) {
    return (
      <div className="page">
        <Alert color="red" title="서버에 연결할 수 없습니다">
          서버 실행 상태를 확인해 주세요.
        </Alert>
      </div>
    );
  }
  if (!me.data.registered) {
    return (
      <div className="page page-narrow">
        <h1 className="page-title">등록되지 않은 PC입니다</h1>
        <Text>서버 운영자에게 이 PC의 IP 주소를 알려 주세요. 등록 후 1분 안에 쓸 수 있습니다.</Text>
        <Text fw={600} mt="sm" size="lg">
          {me.data.ip}
        </Text>
      </div>
    );
  }

  const allProjects = projects.data ?? [];
  const simulation = !!me.data.simulation;
  const allUsers = users.data ?? [];

  return (
    <>
      <TopNav
        route={page ?? route}
        me={me.data}
        projects={allProjects}
        prefs={prefs.data}
        settings={settings.data}
        navigate={navigate}
        onCreate={() => setCreateOpen(true)}
        onIssue={openIssue}
        mobileOpen={mobileOpen}
        setMobileOpen={setMobileOpen}
        canCreate={allProjects.some(p => !p.archived)}
      />
      {simulation && <SimulationBanner me={me.data} />}
      <StatusBanners realtime={realtime} me={me.data} />
      <div className="app-body">
        {currentProject && (
          <ProjectSidebar
            project={currentProject}
            view={pageView}
            navigate={navigate}
            collapsed={sidebarCollapsed && !mobile}
            setCollapsed={setSidebarCollapsed}
            mobileHidden={mobile}
          />
        )}
        <main className="app-main">
          {error && (
            <Alert color="red" m="md" withCloseButton onClose={() => setError('')}>
              {error}
            </Alert>
          )}
          <PageContent
            page={page}
            me={me.data}
            projects={allProjects}
            projectsLoaded={!!projects.data}
            prefs={prefs.data ?? []}
            settings={settings.data}
            users={allUsers}
            currentProject={currentProject}
            pageView={pageView}
            issueId={issueId}
            navigate={navigate}
            openIssue={openIssue}
            openIssueById={openIssueById}
            projectCreateOpen={projectCreateOpen}
            setProjectCreateOpen={setProjectCreateOpen}
          />
        </main>
      </div>
      <MobileMenu
        opened={mobileOpen}
        onClose={closeMobileMenu}
        navigate={navigate}
        route={page ?? route}
        projects={allProjects}
        prefs={prefs.data}
      />
      <Tour
        opened={tourOpen}
        onClose={() => setTourOpen(false)}
        navigate={navigate}
        project={
          sortProjects(
            allProjects.filter(p => !p.archived),
            prefs.data,
          )[0] ?? null
        }
      />
      <div className="corner-actions">
        <button
          type="button"
          className="help-fab"
          data-tour="help"
          onClick={() => setTourOpen(true)}
          aria-label="사용법 안내 보기"
        >
          <span className="help-fab-icon" aria-hidden="true">
            ?
          </span>
          사용법
        </button>
        <SimulationButton active={simulation} />
      </div>
      <IssueDetail
        id={issueId}
        close={closeIssue}
        onEditingChange={setIsEditing}
        editors={realtime.editors}
        currentUserId={me.data.user.id}
        onOpenIssue={openIssueById}
      />
      <CreateIssue
        opened={createOpen}
        onClose={() => setCreateOpen(false)}
        projects={allProjects}
        defaultProject={currentProject?.key}
        users={allUsers}
        currentUserId={me.data.user.id}
        onOpenIssue={item => {
          setCreateOpen(false);
          openIssue(item);
        }}
      />
    </>
  );
}

// 화면 위쪽 안내 띠: 연결 끊김, 새 버전, 저장 공간 부족, 팀원 설정 오류
function StatusBanners({ realtime, me }) {
  return (
    <>
      {!realtime.online && (
        <Alert color="yellow" radius={0} py={6}>
          서버와 연결이 끊겼습니다. 다시 연결하는 중입니다. 작성 중인 글은 브라우저에 보관됩니다.
        </Alert>
      )}
      {realtime.outdated && (
        <Alert color="blue" radius={0} py={6}>
          새 버전이 있습니다.{' '}
          <Button size="compact-xs" variant="subtle" onClick={() => location.reload()}>
            새로고침
          </Button>
        </Alert>
      )}
      {me.disk_warning && (
        <Alert color="red" radius={0} py={6}>
          서버 저장 공간이 부족합니다. 남은 공간:{' '}
          {(me.disk_warning.free_bytes / 1073741824).toFixed(1)} GiB
        </Alert>
      )}
      {me.configuration_error && (
        <Alert color="red" radius={0} py={6} title="팀원 설정 오류">
          {me.configuration_error}
        </Alert>
      )}
    </>
  );
}
