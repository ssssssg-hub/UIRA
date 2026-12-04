// 사용자·프로젝트 아바타.
import React from 'react';
import { Avatar, Group, Text, Tooltip } from '@mantine/core';

// 사용자 아바타: 이름 첫 글자와 사용자별 고정 색.
const AVATAR_COLORS = [
  'blue',
  'green',
  'violet',
  'orange',
  'teal',
  'pink',
  'cyan',
  'grape',
  'indigo',
  'lime',
];
export function UserAvatar({ user, size = 24, withTooltip = true }) {
  if (!user) {
    const empty = (
      <span
        className="avatar-empty"
        style={{ width: size, height: size }}
        aria-label="담당자 없음"
        role="img"
      />
    );
    return withTooltip ? <Tooltip label="담당자 없음">{empty}</Tooltip> : empty;
  }
  const name = user.display_name ?? user.name ?? '';
  const node = (
    <Avatar
      size={size}
      radius="xl"
      variant="light"
      color={AVATAR_COLORS[(user.id ?? 0) % AVATAR_COLORS.length]}
      className="tracker-avatar"
      style={{ opacity: user.is_active === false ? 0.5 : 1 }}
      aria-label={name}
    >
      <span style={{ fontSize: Math.max(10, Math.round(size * 0.42)), fontWeight: 600 }}>
        {name.slice(0, 1)}
      </span>
    </Avatar>
  );
  return withTooltip ? (
    <Tooltip label={name + (user.is_active === false ? ' (비활성)' : '')}>{node}</Tooltip>
  ) : (
    node
  );
}
export function UserLabel({ user, size = 24, empty = '할당되지 않음' }) {
  return (
    <Group gap={8} wrap="nowrap">
      <UserAvatar user={user} size={size} withTooltip={false} />
      <Text size="sm" truncate>
        {user
          ? (user.display_name ?? user.name) + (user.is_active === false ? ' (비활성)' : '')
          : empty}
      </Text>
    </Group>
  );
}

// 프로젝트 아바타: 키 첫 글자를 담은 색 사각형.
export function ProjectAvatar({ project, size = 24 }) {
  const color = AVATAR_COLORS[(project?.id ?? 0) % AVATAR_COLORS.length];
  return (
    <Avatar size={size} radius="md" variant="light" color={color} className="tracker-avatar">
      <span style={{ fontSize: Math.round(size * 0.45), fontWeight: 700 }}>
        {(project?.name ?? project?.key ?? '?').slice(0, 1)}
      </span>
    </Avatar>
  );
}
