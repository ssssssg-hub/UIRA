// 프로젝트 화면 왼쪽 사이드바: 보기(타임라인·보드·목록)와 프로젝트 설정. 넓은 화면에서 접을 수 있다.
import React from 'react';
import { Text, Tooltip } from '@mantine/core';
import { Icon, ProjectAvatar } from '../../ui';
import { PROJECT_VIEWS } from './projectMenu';

export default function ProjectSidebar({
  project,
  view,
  navigate,
  collapsed,
  setCollapsed,
  mobileHidden,
}) {
  if (!project) return null;
  return (
    <div className="sidebar-wrap" data-mobile-hidden={mobileHidden || undefined}>
      <nav
        className="sidebar"
        data-tour="sidebar"
        data-collapsed={collapsed || undefined}
        aria-label="프로젝트 메뉴"
      >
        <div className="sidebar-content">
          <div className="sidebar-project">
            <ProjectAvatar project={project} size={32} />
            <div style={{ minWidth: 0 }}>
              <Text fw={600} size="sm" truncate>
                {project.name}
              </Text>
              <Text size="xs" c="dimmed">
                {project.archived ? '보관된 프로젝트' : `프로젝트 키 ${project.key}`}
              </Text>
            </div>
          </div>
          <div className="sidebar-heading">계획</div>
          {PROJECT_VIEWS.map(item => (
            <button
              key={item.view}
              type="button"
              className="nav-item"
              data-active={view === item.view || undefined}
              aria-current={view === item.view ? 'page' : undefined}
              onClick={() => navigate(`/projects/${project.key}/${item.view}`)}
            >
              {item.icon(16)}
              {item.label}
            </button>
          ))}
          <div className="sidebar-heading">프로젝트</div>
          <button
            type="button"
            className="nav-item"
            data-active={view === 'settings' || undefined}
            onClick={() => navigate(`/projects/${project.key}/settings`)}
          >
            {Icon.gear(16)}프로젝트 설정
          </button>
        </div>
      </nav>
      <Tooltip label={collapsed ? '사이드바 펼치기' : '사이드바 접기'} position="right">
        <button
          type="button"
          className="sidebar-toggle topnav-hide-sm"
          onClick={() => setCollapsed(c => !c)}
          aria-label={collapsed ? '사이드바 펼치기' : '사이드바 접기'}
        >
          {collapsed ? Icon.chevronRight(14) : Icon.chevronLeft(14)}
        </button>
      </Tooltip>
    </div>
  );
}
