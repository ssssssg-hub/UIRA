import React from 'react';
import { Text } from '@mantine/core';
import { ISSUE_KEY_PATTERN } from '../lib/issueMeta';

// 글 안의 이슈 번호(예: DEV-12)를 그 이슈로 가는 링크로 바꿔 보여 준다.
// 링크를 누르면 App의 내부 링크 처리기가 새로고침 없이 이슈 창을 연다.
export default function IssueKeyText({ children }) {
  const parts = String(children ?? '').split(ISSUE_KEY_PATTERN);
  return (
    <Text style={{ whiteSpace: 'pre-wrap' }}>
      {parts.map((part, index) =>
        index % 2 === 1 ? (
          <a key={index} href={`/${part}`}>
            {part}
          </a>
        ) : (
          part
        ),
      )}
    </Text>
  );
}
