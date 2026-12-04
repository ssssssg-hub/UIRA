import React, { useLayoutEffect, useRef } from 'react';

// CSS `field-sizing: content`를 지원하는 브라우저는 CSS만으로 높이가 내용에 맞춰진다(.auto-textarea).
// 지원하지 않는 브라우저에서만 입력할 때마다 높이를 직접 잰다.
const FITS_CONTENT = typeof CSS !== 'undefined' && CSS.supports('field-sizing', 'content');

export default function AutoTextarea({ className, value, minHeight = 0, style, ...props }) {
  const ref = useRef(null);

  useLayoutEffect(() => {
    const element = ref.current;
    if (FITS_CONTENT || !element) return;
    element.style.height = 'auto';
    element.style.height = `${Math.max(minHeight, element.scrollHeight)}px`;
  }, [value, minHeight]);

  return (
    <textarea
      ref={ref}
      className={`auto-textarea ${className ?? ''}`}
      value={value}
      rows={1}
      style={{ minHeight: minHeight || undefined, ...style }}
      {...props}
    />
  );
}
