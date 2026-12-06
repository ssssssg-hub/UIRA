import React, { useEffect, useRef, useState } from 'react';
import { Popover, Text, TextInput } from '@mantine/core';
import { useDebouncedValue } from '@mantine/hooks';
import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { Icon, ProjectAvatar, TypeIcon } from '../../ui';
import { request } from '../../api/client';
import { isComposing } from '../../lib/keyboard';

// 상단 검색: Ctrl/⌘+K 또는 / 로 포커스. 화살표와 Enter로 결과를 고른다.
export default function QuickSearch({ onIssue, onProject }) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState('');
  const [active, setActive] = useState(0);
  const [debounced] = useDebouncedValue(query.trim(), 150);
  const input = useRef(null);
  const pendingEnter = useRef(false); // 결과를 불러오는 중에 누른 Enter
  useEffect(() => {
    function key(e) {
      if (isComposing(e) || document.querySelector('.tour-layer')) return;
      const typing =
        /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) || e.target.isContentEditable;
      if (
        ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') ||
        (e.key === '/' && !typing && !e.ctrlKey && !e.metaKey)
      ) {
        e.preventDefault();
        input.current?.focus();
        setOpen(true);
      }
    }
    window.addEventListener('keydown', key);
    return () => window.removeEventListener('keydown', key);
  }, []);
  const results = useQuery({
    queryKey: ['search', debounced],
    enabled: open && !!debounced,
    placeholderData: keepPreviousData,
    queryFn: () => request(`/search?q=${encodeURIComponent(debounced)}`),
  });
  const items = [
    ...(results.data?.issues ?? []).map(i => ({ kind: 'issue', key: `i${i.id}`, data: i })),
    ...(results.data?.projects ?? []).map(p => ({ kind: 'project', key: `p${p.key}`, data: p })),
  ];
  useEffect(() => setActive(0), [debounced]);
  const settled =
    !!results.data &&
    !results.isPlaceholderData &&
    !results.isFetching &&
    query.trim() === debounced;
  useEffect(() => {
    if (settled && pendingEnter.current) {
      pendingEnter.current = false;
      choose(items[0]);
    }
  }, [settled]);
  function choose(item) {
    pendingEnter.current = false;
    if (!item) return;
    if (item.kind === 'issue') onIssue(item.data);
    else onProject(item.data.key);
    setOpen(false);
    setQuery('');
    input.current?.blur();
  }
  const issueItems = items.filter(i => i.kind === 'issue');
  const projectItems = items.filter(i => i.kind === 'project');
  const row = (item, index) => (
    <button
      key={item.key}
      type="button"
      className="popover-row"
      data-active={index === active || undefined}
      onMouseEnter={() => setActive(index)}
      onMouseDown={e => e.preventDefault()}
      onClick={() => choose(item)}
      style={{ padding: '8px 16px', alignItems: 'center' }}
    >
      {item.kind === 'issue' ? (
        <TypeIcon type={item.data.type} />
      ) : (
        <ProjectAvatar project={item.data} size={20} />
      )}
      <div style={{ minWidth: 0, flex: 1 }}>
        <Text size="sm" truncate>
          {item.kind === 'issue' ? item.data.title : item.data.name}
        </Text>
        <Text size="xs" c="dimmed" truncate>
          {item.kind === 'issue'
            ? `${item.data.project_key}-${item.data.number} · ${item.data.project_name}`
            : `${item.data.key}${item.data.archived ? ' · 보관됨' : ''}`}
        </Text>
      </div>
    </button>
  );
  return (
    <Popover
      opened={open && !!query.trim()}
      onChange={setOpen}
      width={420}
      position="bottom-end"
      withinPortal
    >
      <Popover.Target>
        <TextInput
          ref={input}
          className="topnav-search"
          data-tour="search"
          aria-label="전체 검색"
          placeholder="검색 (Ctrl K)"
          leftSection={Icon.search(16)}
          value={query}
          onFocus={() => setOpen(true)}
          onBlur={() => setTimeout(() => setOpen(false), 150)}
          onChange={e => {
            setQuery(e.currentTarget.value);
            setOpen(true);
          }}
          onKeyDown={e => {
            if (isComposing(e)) return;
            if (e.key === 'Escape') {
              setOpen(false);
              input.current?.blur();
            }
            if (e.key === 'ArrowDown') {
              e.preventDefault();
              setActive(a => Math.min(a + 1, items.length - 1));
            }
            if (e.key === 'ArrowUp') {
              e.preventDefault();
              setActive(a => Math.max(a - 1, 0));
            }
            if (e.key === 'Enter') {
              e.preventDefault();
              if (settled) choose(items[active]);
              else pendingEnter.current = true;
            }
          }}
        />
      </Popover.Target>
      <Popover.Dropdown p={0} style={{ maxHeight: 480, overflowY: 'auto' }}>
        <div style={{ padding: '4px 0' }}>
          {results.isError && (
            <Text c="red" size="sm" p="sm">
              검색하지 못했습니다.
            </Text>
          )}
          {issueItems.length > 0 && <div className="popover-heading">이슈</div>}
          {issueItems.map(item => row(item, items.indexOf(item)))}
          {projectItems.length > 0 && <div className="popover-heading">프로젝트</div>}
          {projectItems.map(item => row(item, items.indexOf(item)))}
          {(results.isFetching || query.trim() !== debounced) && !items.length && (
            <Text size="sm" c="dimmed" p="sm">
              검색 중...
            </Text>
          )}
          {results.data && !results.isFetching && query.trim() === debounced && !items.length && (
            <Text size="sm" c="dimmed" p="sm">
              "{debounced}"에 대한 결과가 없습니다.
            </Text>
          )}
        </div>
      </Popover.Dropdown>
    </Popover>
  );
}
