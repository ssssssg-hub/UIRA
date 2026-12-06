// 주소에 맞는 본문 화면을 고른다.
import React from 'react';
import { Button, Loader, Text } from '@mantine/core';
import Calendar from '../features/calendar/Calendar';
import MyWork from '../features/home/MyWork';
import ProjectPage from '../features/projects/ProjectPage';
import Projects from '../features/projects/Projects';
import Settings from '../features/settings/Settings';
import Trash from '../features/settings/Trash';

const Loading = () => (
  <div className="page">
    <Loader size="sm" />
  </div>
);

export default function PageContent({
  page,
  me,
  projects,
  projectsLoaded,
  prefs,
  settings,
  users,
  currentProject,
  pageView,
  issueId,
  navigate,
  openIssue,
  openIssueById,
  projectCreateOpen,
  setProjectCreateOpen,
}) {
  if (!page) return <Loading />;

  switch (page.kind) {
    case 'home':
      return (
        <MyWork
          onIssue={openIssue}
          projects={projects}
          prefs={prefs}
          navigate={navigate}
          settings={settings}
          onCreateProject={() => navigate('/projects?create=1')}
        />
      );
    case 'projects':
      return (
        <Projects
          projects={projects}
          prefs={prefs}
          users={users}
          navigate={navigate}
          createOpen={projectCreateOpen || !!page.create}
          setCreateOpen={open => {
            setProjectCreateOpen(open);
            if (!open && page.create) navigate('/projects', { replace: true });
          }}
        />
      );
    case 'calendar':
      return (
        <div className="page">
          <Calendar
            users={users}
            projects={projects}
            onIssue={openIssue}
            settings={settings}
            meId={me.user?.id}
          />
        </div>
      );
    case 'settings':
      return (
        <div className="page page-narrow">
          {settings ? (
            <Settings
              settings={settings}
              projects={projects.filter(p => !p.archived)}
              prefs={prefs}
            />
          ) : (
            <Loader size="sm" />
          )}
        </div>
      );
    case 'trash':
      return (
        <div className="page page-narrow">
          <Trash canEmpty={me.ip === '127.0.0.1'} />
        </div>
      );
    case 'project':
      if (projectsLoaded && !currentProject) {
        return (
          <div className="page">
            <h1 className="page-title">프로젝트를 찾을 수 없습니다</h1>
            <Text mb="md">{page.key} 프로젝트가 없거나 삭제되었습니다.</Text>
            <Button onClick={() => navigate('/projects')}>모든 프로젝트 보기</Button>
          </div>
        );
      }
      if (!currentProject || !pageView) return <Loading />;
      return (
        <ProjectPage
          project={currentProject}
          view={pageView}
          users={users}
          navigate={navigate}
          onOpenIssue={id => openIssueById(id)}
          selectedIssueId={issueId}
        />
      );
    default:
      return <Loading />;
  }
}
