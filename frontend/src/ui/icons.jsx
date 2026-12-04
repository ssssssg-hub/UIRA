// 공용 아이콘(16×16 선 아이콘)과 이슈 유형·우선순위 아이콘. 색은 theme.js의 Mantine 색 단계만 쓴다.
import React from 'react';
import { Tooltip } from '@mantine/core';
import { priorityLabel, typeLabel } from '../lib/issueMeta';

const svg = (size, children, props = {}) => (
  <svg
    width={size}
    height={size}
    viewBox="0 0 16 16"
    fill="none"
    aria-hidden="true"
    focusable="false"
    {...props}
  >
    {children}
  </svg>
);
const stroke = {
  stroke: 'currentColor',
  strokeWidth: 1.5,
  strokeLinecap: 'round',
  strokeLinejoin: 'round',
};

export const Icon = {
  plus: (s = 16) => svg(s, <path d="M8 3v10M3 8h10" {...stroke} />),
  search: (s = 16) =>
    svg(
      s,
      <>
        <circle cx="7" cy="7" r="4.25" {...stroke} />
        <path d="m10.5 10.5 3 3" {...stroke} />
      </>,
    ),
  bell: (s = 16) =>
    svg(
      s,
      <>
        <path d="M4 11.5V7a4 4 0 1 1 8 0v4.5l1 1H3l1-1Z" {...stroke} />
        <path d="M6.5 14h3" {...stroke} />
      </>,
    ),
  gear: (s = 16) =>
    svg(
      s,
      <>
        <circle cx="8" cy="8" r="2" {...stroke} />
        <path
          d="M8 1.75v1.5M8 12.75v1.5M1.75 8h1.5M12.75 8h1.5M3.6 3.6l1.05 1.05M11.35 11.35l1.05 1.05M3.6 12.4l1.05-1.05M11.35 4.65l1.05-1.05"
          {...stroke}
        />
      </>,
    ),
  chevronDown: (s = 16) => svg(s, <path d="m4.5 6.5 3.5 3.5 3.5-3.5" {...stroke} />),
  chevronRight: (s = 16) => svg(s, <path d="m6.5 4.5 3.5 3.5-3.5 3.5" {...stroke} />),
  chevronLeft: (s = 16) => svg(s, <path d="M9.5 4.5 6 8l3.5 3.5" {...stroke} />),
  close: (s = 16) => svg(s, <path d="m4 4 8 8M12 4l-8 8" {...stroke} />),
  more: (s = 16) =>
    svg(
      s,
      <>
        <circle cx="3.5" cy="8" r="1.25" fill="currentColor" />
        <circle cx="8" cy="8" r="1.25" fill="currentColor" />
        <circle cx="12.5" cy="8" r="1.25" fill="currentColor" />
      </>,
    ),
  board: (s = 16) =>
    svg(
      s,
      <>
        <rect x="2" y="2.5" width="3.5" height="11" rx="1" {...stroke} />
        <rect x="6.75" y="2.5" width="3.5" height="7" rx="1" {...stroke} />
        <rect x="11.5" y="2.5" width="2.5" height="9" rx="1" {...stroke} />
      </>,
    ),
  list: (s = 16) =>
    svg(s, <path d="M5.5 4h8M5.5 8h8M5.5 12h8M2.5 4h.01M2.5 8h.01M2.5 12h.01" {...stroke} />),
  timeline: (s = 16) =>
    svg(s, <path d="M2.5 4h6M5 8h7.5M3.5 12h5" {...stroke} strokeWidth={2.25} />),
  calendar: (s = 16) =>
    svg(
      s,
      <>
        <rect x="2.25" y="3" width="11.5" height="10.75" rx="1.5" {...stroke} />
        <path d="M2.25 6.5h11.5M5.5 1.75v2.5M10.5 1.75v2.5" {...stroke} />
      </>,
    ),
  home: (s = 16) =>
    svg(
      s,
      <>
        <circle cx="8" cy="5.5" r="2.75" {...stroke} />
        <path d="M2.75 14c.5-2.75 2.6-4.25 5.25-4.25S12.75 11.25 13.25 14" {...stroke} />
      </>,
    ),
  folder: (s = 16) =>
    svg(
      s,
      <path
        d="M2 4.5c0-.7.55-1.25 1.25-1.25h3l1.5 1.5h5c.7 0 1.25.55 1.25 1.25v6.25c0 .7-.55 1.25-1.25 1.25h-9.5C2.55 13.5 2 12.95 2 12.25V4.5Z"
        {...stroke}
      />,
    ),
  trash: (s = 16) =>
    svg(
      s,
      <path
        d="M3 4.5h10M6.5 4.5V3h3v1.5M4.25 4.5l.6 8.5c.05.6.55 1 1.1 1h4.1c.55 0 1.05-.4 1.1-1l.6-8.5"
        {...stroke}
      />,
    ),
  attach: (s = 16) =>
    svg(
      s,
      <path
        d="m13 7.5-5.2 5.2a3 3 0 0 1-4.25-4.25l5.5-5.5a2 2 0 0 1 2.85 2.85l-5.4 5.4a1 1 0 0 1-1.4-1.4l4.9-4.9"
        {...stroke}
      />,
    ),
  child: (s = 16) =>
    svg(
      s,
      <>
        <rect x="2" y="2" width="6" height="5" rx="1" {...stroke} />
        <rect x="8" y="9" width="6" height="5" rx="1" {...stroke} />
        <path d="M5 7v4.5h3" {...stroke} />
      </>,
    ),
  check: (s = 16) => svg(s, <path d="m3.5 8.5 3 3 6-7" {...stroke} />),
  sidebar: (s = 16) =>
    svg(
      s,
      <>
        <rect x="2" y="2.5" width="12" height="11" rx="1.5" {...stroke} />
        <path d="M6 2.5v11" {...stroke} />
      </>,
    ),
  menu: (s = 16) => svg(s, <path d="M2.5 4h11M2.5 8h11M2.5 12h11" {...stroke} />),
  expand: (s = 16) =>
    svg(s, <path d="M9.5 2.5h4v4M6.5 13.5h-4v-4M13.5 2.5 9 7M2.5 13.5 7 9" {...stroke} />),
  link: (s = 16) =>
    svg(
      s,
      <path
        d="M6.75 9.25a2.5 2.5 0 0 0 3.55 0l2.2-2.2a2.5 2.5 0 0 0-3.55-3.55l-.7.7M9.25 6.75a2.5 2.5 0 0 0-3.55 0l-2.2 2.2a2.5 2.5 0 0 0 3.55 3.55l.7-.7"
        {...stroke}
      />,
    ),
  play: (s = 16) => svg(s, <path d="M5.5 3.75v8.5l6.5-4.25-6.5-4.25Z" {...stroke} />),
  edit: (s = 16) => svg(s, <path d="M10.5 2.5 13.5 5.5 6 13H3v-3l7.5-7.5ZM9 4l3 3" {...stroke} />),
  checklist: (s = 16) =>
    svg(
      s,
      <>
        <path d="m2.5 4.25 1.25 1.25 2-2.25M2.5 10.25l1.25 1.25 2-2.25" {...stroke} />
        <path d="M8 4.5h5.5M8 10.5h5.5" {...stroke} />
      </>,
    ),
};

// 이슈 유형: Jira처럼 색이 있는 작은 사각형 아이콘으로 구분한다.
const typeColor = {
  epic: 'var(--mantine-color-violet-6)',
  task: 'var(--mantine-color-blue-5)',
  bug: 'var(--mantine-color-red-6)',
  subtask: 'var(--mantine-color-blue-4)',
};
export function TypeIcon({ type, size = 16 }) {
  const glyph = {
    epic: <path d="M8.9 3 5.2 8.6h2.6L7.1 13l3.7-5.6H8.2L8.9 3Z" fill="#fff" />,
    task: (
      <path
        d="m4.6 8.2 2.2 2.2 4.6-4.8"
        stroke="#fff"
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
        fill="none"
      />
    ),
    bug: <circle cx="8" cy="8" r="3" fill="#fff" />,
    subtask: (
      <>
        <rect
          x="4"
          y="4"
          width="4.5"
          height="4.5"
          rx=".8"
          stroke="#fff"
          strokeWidth="1.3"
          fill="none"
        />
        <rect x="7.5" y="7.5" width="4.5" height="4.5" rx=".8" fill="#fff" />
      </>
    ),
  }[type];
  return (
    <Tooltip label={typeLabel(type)}>
      <span
        className="type-icon"
        style={{ width: size, height: size }}
        aria-label={typeLabel(type)}
        role="img"
      >
        {svg(
          size,
          <>
            <rect
              x="0"
              y="0"
              width="16"
              height="16"
              rx="3"
              fill={typeColor[type] ?? 'var(--mantine-color-gray-5)'}
            />
            {glyph}
          </>,
        )}
      </span>
    </Tooltip>
  );
}

// 우선순위: Jira의 5단계 화살표 아이콘.
export function PriorityIcon({ priority, size = 16 }) {
  const up = 'M4 10.5 8 6.5l4 4';
  const down = 'M4 5.5l4 4 4-4';
  const shape =
    {
      highest: [<path key="a" d="M4 8.5 8 4.5l4 4" />, <path key="b" d="M4 12.5 8 8.5l4 4" />],
      high: [<path key="a" d={up} />],
      medium: [<path key="a" d="M3.5 6.5h9M3.5 9.5h9" />],
      low: [<path key="a" d={down} />],
      lowest: [<path key="a" d="M4 3.5l4 4 4-4" />, <path key="b" d="M4 7.5l4 4 4-4" />],
    }[priority] ?? [];
  const color = {
    highest: 'var(--mantine-color-red-6)',
    high: 'var(--mantine-color-red-5)',
    medium: 'var(--mantine-color-orange-6)',
    low: 'var(--mantine-color-blue-5)',
    lowest: 'var(--mantine-color-blue-4)',
  }[priority];
  return (
    <Tooltip label={`우선순위: ${priorityLabel(priority)}`}>
      <span
        className="type-icon"
        style={{ color, width: size, height: size }}
        role="img"
        aria-label={`우선순위 ${priorityLabel(priority)}`}
      >
        {svg(
          size,
          <g stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            {shape}
          </g>,
        )}
      </span>
    </Tooltip>
  );
}
