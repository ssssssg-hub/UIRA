// 상태 배지(로젠지)와 기한 표시.
import React from 'react';
import { Tooltip } from '@mantine/core';
import { shortDate, todayString } from '../lib/format';
import { toneOf } from '../lib/issueMeta';
import { Icon } from './icons';

// 상태 배지(로젠지): 분류에 따라 회색·파랑·녹색.
export function Lozenge({ tone = 'todo', children, bold = true, color }) {
  return (
    <span className="lozenge" data-tone={tone} data-color={color} data-bold={bold || undefined}>
      {children}
    </span>
  );
}
export function StatusLozenge({ status }) {
  if (!status) return null;
  return <Lozenge tone={toneOf(status.category)}>{status.name}</Lozenge>;
}

// 기한: 지났으면 빨간색(완료한 이슈는 제외).
export function DueDate({ day, done }) {
  if (!day) return null;
  const overdue = !done && day < todayString();
  return (
    <Tooltip label={overdue ? '기한 지남' : '기한'}>
      <span className="due-chip" data-overdue={overdue || undefined}>
        {Icon.calendar(12)}
        {shortDate(day)}
      </span>
    </Tooltip>
  );
}
