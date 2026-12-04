import React, { useState } from 'react';
import { TextInput } from '@mantine/core';
import { shortDate } from '../lib/format';
import { isComposing } from '../lib/keyboard';

// 날짜 입력: 비어 있으면 "없음", 값이 있으면 "11월 20일"처럼 보이다가 누르면 달력 입력으로 바뀐다.
export default function DateField({
  value,
  onChange,
  onCommit,
  onEscape,
  label,
  disabled,
  className,
}) {
  const [editing, setEditing] = useState(false);
  if (!editing) {
    return (
      <TextInput
        className={className}
        aria-label={label}
        readOnly
        disabled={disabled}
        value={value ? shortDate(value) : ''}
        placeholder="없음"
        onFocus={() => !disabled && setEditing(true)}
        onClick={() => !disabled && setEditing(true)}
        style={{ cursor: disabled ? 'default' : 'pointer' }}
      />
    );
  }
  return (
    <TextInput
      className={className}
      type="date"
      aria-label={label}
      data-mantine-stop-propagation="true"
      autoFocus
      disabled={disabled}
      value={value ?? ''}
      onChange={e => onChange(e.target.value || null)}
      onBlur={() => {
        setEditing(false);
        onCommit();
      }}
      onKeyDown={e => {
        if (e.key === 'Enter' && !isComposing(e)) e.currentTarget.blur();
        if (e.key === 'Escape') {
          onEscape(e);
          setEditing(false);
        }
      }}
    />
  );
}
