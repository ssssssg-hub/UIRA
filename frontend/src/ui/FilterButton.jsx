// 툴바용 필터 버튼. 평소에는 "에픽 ⌄"처럼 글자만 보이고, 고르면 "에픽: 결제 개편"이 파란 칩으로 바뀐다.
import React, { useState } from 'react';
import { ActionIcon, Button, Group, Menu, Text, TextInput, Tooltip } from '@mantine/core';
import { Icon } from './icons';

export default function FilterButton({
  label,
  value,
  onChange,
  options,
  searchable = false,
  renderOption,
  clearable = true,
  showValue = true,
  width = 260,
}) {
  const [search, setSearch] = useState('');
  const selected = options.find(o => o.value === value);
  const q = search.trim().toLowerCase();
  const shown = q ? options.filter(o => o.label.toLowerCase().includes(q)) : options;
  const active = clearable && !!selected;
  return (
    <Group gap={0} wrap="nowrap" className="filter-button" data-active={active || undefined}>
      <Menu position="bottom-start" width={width} onClose={() => setSearch('')}>
        <Menu.Target>
          <Button
            variant={active ? 'light' : 'subtle'}
            color={active ? 'blue' : 'gray'}
            rightSection={Icon.chevronDown(14)}
            aria-label={label}
            className="filter-button-target"
          >
            <span className="filter-button-text">
              {label}
              {showValue && selected ? (
                <>
                  : <b>{selected.label}</b>
                </>
              ) : null}
            </span>
          </Button>
        </Menu.Target>
        <Menu.Dropdown>
          {searchable && (
            <TextInput
              size="xs"
              m={4}
              autoFocus
              aria-label={`${label} 찾기`}
              placeholder="찾기"
              leftSection={Icon.search(12)}
              value={search}
              onChange={e => setSearch(e.currentTarget.value)}
              onKeyDown={e => e.stopPropagation()}
            />
          )}
          {shown.length === 0 && (
            <Text size="sm" c="dimmed" px="sm" py={6}>
              항목이 없습니다
            </Text>
          )}
          <div style={{ maxHeight: 320, overflowY: 'auto' }}>
            {shown.map(o => (
              <Menu.Item
                key={o.value}
                onClick={() => onChange(o.value === value && clearable ? null : o.value)}
                rightSection={o.value === value ? Icon.check(14) : null}
              >
                {renderOption ? renderOption(o) : o.label}
              </Menu.Item>
            ))}
          </div>
        </Menu.Dropdown>
      </Menu>
      {active && (
        <Tooltip label={`${label} 필터 지우기`}>
          <ActionIcon
            variant="light"
            color="blue"
            className="filter-button-clear"
            onClick={() => onChange(null)}
            aria-label={`${label} 필터 지우기`}
          >
            {Icon.close(12)}
          </ActionIcon>
        </Tooltip>
      )}
    </Group>
  );
}
