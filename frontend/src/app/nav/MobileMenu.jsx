import React from 'react';
import { Drawer } from '@mantine/core';
import { Icon, ProjectAvatar } from '../../ui';
import { sortProjects } from '../../lib/projects';
import { PROJECT_VIEWS, SETTINGS_VIEW } from './projectMenu';

// 좁은 화면에서 쓰는 전체 메뉴.
export default function MobileMenu({ opened, onClose, navigate, route, projects, prefs }) {
  const go = path => {
    navigate(path);
    onClose();
  };
  return (
    <Drawer opened={opened} onClose={onClose} size={280} title="메뉴" padding="sm">
      <button
        type="button"
        className="nav-item"
        data-active={route.kind === 'home' || undefined}
        onClick={() => go('/')}
      >
        {Icon.home(16)}내 업무
      </button>
      <button
        type="button"
        className="nav-item"
        data-active={route.kind === 'projects' || undefined}
        onClick={() => go('/projects')}
      >
        {Icon.folder(16)}프로젝트
      </button>
      <button
        type="button"
        className="nav-item"
        data-active={route.kind === 'calendar' || undefined}
        onClick={() => go('/calendar')}
      >
        {Icon.calendar(16)}캘린더
      </button>
      <button
        type="button"
        className="nav-item"
        data-active={route.kind === 'trash' || undefined}
        onClick={() => go('/trash')}
      >
        {Icon.trash(16)}휴지통
      </button>
      <button
        type="button"
        className="nav-item"
        data-active={route.kind === 'settings' || undefined}
        onClick={() => go('/settings')}
      >
        {Icon.gear(16)}개인 설정
      </button>
      <div className="sidebar-heading">프로젝트</div>
      {sortProjects(
        projects.filter(p => !p.archived),
        prefs,
      ).map(p => (
        <div key={p.key}>
          <button
            type="button"
            className="nav-item"
            data-active={route.key === p.key || undefined}
            onClick={() => go(`/projects/${p.key}`)}
          >
            <ProjectAvatar project={p} size={20} />
            {p.name}
          </button>
          {route.key === p.key &&
            PROJECT_VIEWS.concat([SETTINGS_VIEW]).map(item => (
              <button
                key={item.view}
                type="button"
                className="nav-item"
                style={{ paddingLeft: 40 }}
                data-active={route.view === item.view || undefined}
                onClick={() => go(`/projects/${p.key}/${item.view}`)}
              >
                {item.icon(14)}
                {item.label}
              </button>
            ))}
        </div>
      ))}
    </Drawer>
  );
}
