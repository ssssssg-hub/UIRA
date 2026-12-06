// Jira 방식의 상단 내비게이션: 홈·프로젝트·캘린더·만들기, 검색·알림·설정·접속자.
import React from 'react';
import { ActionIcon, Burger, Button, Menu, Text, Tooltip } from '@mantine/core';
import { Icon, ProjectAvatar, UserAvatar } from '../../ui';
import { sortProjects } from '../../lib/projects';
import Notifications from './Notifications';
import QuickSearch from './QuickSearch';

export default function TopNav({
  route,
  me,
  projects,
  prefs,
  settings,
  navigate,
  onCreate,
  onIssue,
  mobileOpen,
  setMobileOpen,
  canCreate,
}) {
  const active = projects.filter(p => !p.archived);
  const sorted = sortProjects(active, prefs);
  const pinned = new Set((prefs ?? []).filter(p => p.pinned).map(p => p.key));
  const inProjects = route.kind === 'projects' || route.kind === 'project';
  return (
    <header className="topnav">
      <Burger
        className="topnav-show-sm"
        size="sm"
        opened={mobileOpen}
        onClick={() => setMobileOpen(o => !o)}
        aria-label={mobileOpen ? '메뉴 닫기' : '메뉴 열기'}
      />
      <button
        type="button"
        className="topnav-brand"
        onClick={() => navigate('/')}
        aria-label="업무 관리 홈"
      >
        <span className="topnav-logo">{Icon.board(14)}</span>
        <span className="topnav-hide-sm">업무 관리</span>
      </button>
      <button
        type="button"
        data-tour="nav-home"
        className="topnav-item topnav-hide-sm"
        data-active={route.kind === 'home' || undefined}
        onClick={() => navigate('/')}
      >
        내 업무
      </button>
      <Menu position="bottom-start" width={280}>
        <Menu.Target>
          <button
            type="button"
            data-tour="nav-projects"
            className="topnav-item topnav-hide-sm"
            data-active={inProjects || undefined}
          >
            프로젝트 {Icon.chevronDown(14)}
          </button>
        </Menu.Target>
        <Menu.Dropdown>
          {sorted.length > 0 && (
            <Menu.Label>{pinned.size ? '고정한 프로젝트와 전체 프로젝트' : '프로젝트'}</Menu.Label>
          )}
          {sorted.slice(0, 10).map(p => (
            <Menu.Item
              key={p.key}
              leftSection={<ProjectAvatar project={p} size={20} />}
              rightSection={
                pinned.has(p.key) ? (
                  <Text size="xs" c="dimmed">
                    고정
                  </Text>
                ) : null
              }
              onClick={() => navigate(`/projects/${p.key}`)}
            >
              {p.name}{' '}
              <Text span size="xs" c="dimmed">
                ({p.key})
              </Text>
            </Menu.Item>
          ))}
          {sorted.length > 0 && <Menu.Divider />}
          <Menu.Item onClick={() => navigate('/projects')}>모든 프로젝트 보기</Menu.Item>
          <Menu.Item onClick={() => navigate('/projects?create=1')}>프로젝트 만들기</Menu.Item>
        </Menu.Dropdown>
      </Menu>
      <button
        type="button"
        data-tour="nav-calendar"
        className="topnav-item topnav-hide-sm"
        data-active={route.kind === 'calendar' || undefined}
        onClick={() => navigate('/calendar')}
      >
        캘린더
      </button>
      <Tooltip label="이슈 만들기 (C)">
        <Button
          data-tour="create"
          ml={8}
          size="sm"
          px={{ base: 10, sm: 16 }}
          leftSection={Icon.plus(16)}
          onClick={onCreate}
          disabled={!canCreate}
          aria-label="만들기"
          styles={{ section: { marginInlineEnd: 'var(--create-gap, 8px)' } }}
        >
          <span className="topnav-hide-sm">만들기</span>
        </Button>
      </Tooltip>
      <span className="topnav-spacer" />
      <QuickSearch onIssue={onIssue} onProject={key => navigate(`/projects/${key}`)} />
      <Notifications
        settings={settings}
        onCalendar={() => navigate('/calendar')}
        onIssue={onIssue}
      />
      <Menu position="bottom-end">
        <Menu.Target>
          <Tooltip label="설정">
            <ActionIcon
              data-tour="settings-menu"
              size={32}
              aria-label="설정 메뉴"
              className="topnav-hide-sm"
            >
              {Icon.gear(18)}
            </ActionIcon>
          </Tooltip>
        </Menu.Target>
        <Menu.Dropdown>
          <Menu.Label>개인</Menu.Label>
          <Menu.Item onClick={() => navigate('/settings')}>개인 설정</Menu.Item>
          <Menu.Label>업무 관리</Menu.Label>
          <Menu.Item onClick={() => navigate('/projects')}>프로젝트</Menu.Item>
          <Menu.Item leftSection={Icon.trash(14)} onClick={() => navigate('/trash')}>
            휴지통
          </Menu.Item>
        </Menu.Dropdown>
      </Menu>
      <Menu position="bottom-end" width={240}>
        <Menu.Target>
          <button
            type="button"
            className="topnav-item"
            style={{ padding: 2, borderRadius: '50%' }}
            aria-label={`접속자 ${me.user.name}`}
          >
            <UserAvatar
              user={{ id: me.user.id, display_name: me.user.name }}
              size={28}
              withTooltip={false}
            />
          </button>
        </Menu.Target>
        <Menu.Dropdown>
          <div style={{ padding: '8px 12px' }}>
            <Text fw={600}>{me.user.name}</Text>
            <Text size="xs" c="dimmed">
              @{me.user.username ?? me.user.id} · {me.ip}
            </Text>
          </div>
          <Menu.Divider />
          <Menu.Item onClick={() => navigate('/settings')}>개인 설정</Menu.Item>
          <Menu.Item onClick={() => navigate('/trash')}>휴지통</Menu.Item>
        </Menu.Dropdown>
      </Menu>
    </header>
  );
}
