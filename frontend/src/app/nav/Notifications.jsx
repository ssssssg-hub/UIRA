import React, { useEffect, useRef, useState } from 'react';
import { ActionIcon, Group, Popover, Switch, Text, Tooltip } from '@mantine/core';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { notifications } from '@mantine/notifications';
import { Icon } from '../../ui';
import { request } from '../../api/client';
import { formatDateTime, relativeTime } from '../../lib/format';

const names = {
  assigned: '님이 나를 담당자로 지정했습니다',
  commented: '님이 댓글을 달았습니다',
  mentioned: '님이 댓글에서 나를 언급했습니다',
  status_changed: '님이 상태를 변경했습니다',
  due_soon: '기한이 다가옵니다',
  event_reminder: '일정이 곧 시작됩니다',
};
const plain = {
  assigned: '담당자로 지정되었습니다',
  commented: '새 댓글이 있습니다',
  mentioned: '댓글에서 멘션되었습니다',
  status_changed: '상태가 변경되었습니다',
  due_soon: '기한이 다가옵니다',
  event_reminder: '일정이 곧 시작됩니다',
};
function target(n) {
  return n.event_title ?? (n.project_key ? `${n.project_key}-${n.number} ${n.issue_title}` : '');
}
function describe(n) {
  return `${plain[n.type] ?? '새 알림'} · ${target(n)}`;
}
function playSound() {
  try {
    const Audio = window.AudioContext || window.webkitAudioContext;
    if (!Audio) return;
    const ctx = new Audio();
    const oscillator = ctx.createOscillator();
    const gain = ctx.createGain();
    oscillator.frequency.value = 660;
    gain.gain.setValueAtTime(0.05, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.15);
    oscillator.connect(gain);
    gain.connect(ctx.destination);
    oscillator.start();
    oscillator.stop(ctx.currentTime + 0.15);
    oscillator.onended = () => ctx.close();
  } catch {
    /* 브라우저가 사용자 조작 전 소리를 막을 수 있다. */
  }
}

export default function Notifications({ onCalendar, onIssue, settings }) {
  const [open, setOpen] = useState(false);
  const [error, setError] = useState('');
  const [unreadOnly, setUnreadOnly] = useState(false);
  const qc = useQueryClient();
  const known = useRef(null);
  const query = useQuery({
    queryKey: ['notifications'],
    refetchInterval: 30000,
    queryFn: () => request('/notifications'),
  });
  useEffect(() => {
    if (!query.data) return;
    document.title = query.data.unread ? `(${query.data.unread}) 업무 관리` : '업무 관리';
    const current = new Map(query.data.items.map(n => [n.id, n.created_at]));
    if (known.current) {
      const fresh = query.data.items.filter(
        n => !n.is_read && known.current.get(n.id) !== n.created_at,
      );
      // 한꺼번에 많이 오면(다시 연결 등) 토스트를 쌓지 않고 한 번만 알린다
      if (fresh.length > 3)
        notifications.show({
          message: `새 알림 ${fresh.length}개가 있습니다. 위쪽 종 아이콘에서 확인하세요.`,
          autoClose: 5000,
        });
      else
        for (const item of fresh)
          notifications.show({
            title: item.actor_name ?? undefined,
            message: describe(item),
            autoClose: 5000,
          });
      if (fresh.length && settings?.notification_sound) playSound();
    }
    known.current = current;
  }, [query.data, settings?.notification_sound]);
  async function read(ids, all = false) {
    try {
      await request('/notifications/read', { method: 'POST', body: { ids, all } });
      qc.invalidateQueries({ queryKey: ['notifications'] });
    } catch (e) {
      setError(e.message || '읽음 처리하지 못했습니다.');
    }
  }
  const unread = query.data?.unread ?? 0;
  const items = (query.data?.items ?? []).filter(n => !unreadOnly || !n.is_read);
  return (
    <Popover opened={open} onChange={setOpen} width={420} position="bottom-end">
      <Popover.Target>
        <Tooltip label="알림">
          <ActionIcon
            data-tour="notifications"
            size={32}
            onClick={() => setOpen(o => !o)}
            aria-label={unread ? `알림 ${unread}개 읽지 않음` : '알림'}
            style={{ position: 'relative', overflow: 'visible' }}
          >
            {Icon.bell(18)}
            {unread > 0 && <span className="topnav-badge">{unread > 9 ? '9+' : unread}</span>}
          </ActionIcon>
        </Tooltip>
      </Popover.Target>
      <Popover.Dropdown p={0}>
        <Group justify="space-between" p="md" pb="xs">
          <Text fw={600} size="lg">
            알림
          </Text>
          <Switch
            size="xs"
            label="읽지 않은 알림만"
            checked={unreadOnly}
            onChange={e => setUnreadOnly(e.currentTarget.checked)}
            labelPosition="left"
          />
        </Group>
        <Group justify="flex-end" px="md" pb="xs">
          <button
            type="button"
            className="comment-actions"
            style={{
              background: 'none',
              border: 0,
              color: 'var(--tracker-link)',
              cursor: 'pointer',
              fontSize: 13,
            }}
            onClick={() => read([], true)}
            disabled={!unread}
          >
            모두 읽음으로 표시
          </button>
        </Group>
        {(error || query.isError) && (
          <Text c="red" size="sm" px="md">
            {error || '알림을 불러오지 못했습니다.'}
          </Text>
        )}
        <div
          style={{
            maxHeight: 480,
            overflowY: 'auto',
            borderTop: '1px solid var(--tracker-border)',
          }}
        >
          {items.length === 0 && (
            <Text c="dimmed" size="sm" p="md">
              {unreadOnly ? '읽지 않은 알림이 없습니다.' : '알림이 없습니다.'}
            </Text>
          )}
          {items.map(n => (
            <button
              key={n.id}
              type="button"
              className="popover-row"
              data-unread={!n.is_read || undefined}
              onClick={() => {
                read([n.id]);
                setOpen(false);
                if (n.event_id) onCalendar();
                else if (n.issue_id)
                  onIssue({ id: n.issue_id, project_key: n.project_key, number: n.number });
              }}
            >
              <span
                className="unread-dot"
                style={{ visibility: n.is_read ? 'hidden' : 'visible' }}
              />
              <div style={{ minWidth: 0, flex: 1 }}>
                <Text size="sm">
                  {n.actor_name ? (
                    <>
                      <b>{n.actor_name}</b> {names[n.type]}
                    </>
                  ) : (
                    (plain[n.type] ?? '새 알림')
                  )}
                </Text>
                <Text size="sm" c="dimmed" truncate>
                  {target(n)}
                </Text>
                <Tooltip label={formatDateTime(n.created_at)}>
                  <Text size="xs" c="dimmed">
                    {relativeTime(n.created_at)}
                  </Text>
                </Tooltip>
              </div>
            </button>
          ))}
        </div>
      </Popover.Dropdown>
    </Popover>
  );
}
