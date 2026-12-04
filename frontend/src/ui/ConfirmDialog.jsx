// 앱 디자인에 맞춘 확인 창(브라우저 기본 confirm 대신).
//
//   const confirm = useConfirm();
//   if (await confirm({ title: '이 댓글을 삭제할까요?', confirmLabel: '삭제', danger: true })) { ... }
//
// 창은 앱에 하나만 두고(ConfirmProvider), 열린 동안에는 useConfirmOpen()이 true다.
// 아래에 깔린 이슈 창 등은 그동안 Esc로 닫히지 않게 이 값을 본다.
import React, { createContext, useCallback, useContext, useMemo, useRef, useState } from 'react';
import { Button, Group, Modal, Text } from '@mantine/core';

const ConfirmContext = createContext({ confirm: async () => false, open: false });

export function ConfirmProvider({ children }) {
  const [request, setRequest] = useState(null);
  const shown = useRef(null); // 닫히는 동안에도 글이 사라지지 않게 마지막 내용을 둔다
  if (request) shown.current = request;

  const confirm = useCallback(
    options => new Promise(resolve => setRequest({ ...options, resolve })),
    [],
  );
  const finish = result => {
    request?.resolve(result);
    setRequest(null);
  };
  const value = useMemo(() => ({ confirm, open: !!request }), [confirm, request]);
  const content = shown.current ?? {};

  return (
    <ConfirmContext.Provider value={value}>
      {children}
      <Modal
        opened={!!request}
        // Esc로 닫을 때는 키 이벤트가 끝난 뒤에 닫는다. 바로 닫으면 같은 Esc를 받은 아래 창(이슈 창 등)이
        // 확인 창이 이미 닫힌 것으로 보고 함께 닫힌다(Mantine은 창마다 window에서 Esc를 받는다).
        onClose={() => setTimeout(() => finish(false), 0)}
        title={content.title}
        size="sm"
        centered
        zIndex={500}
      >
        {content.message && (
          <Text size="sm" c="dimmed">
            {content.message}
          </Text>
        )}
        <Group justify="flex-end" mt="lg" gap={8}>
          <Button variant="subtle" color="gray" data-confirm="cancel" onClick={() => finish(false)}>
            {content.cancelLabel ?? '취소'}
          </Button>
          <Button
            color={content.danger ? 'red' : 'blue'}
            data-confirm="ok"
            data-autofocus
            onClick={() => finish(true)}
          >
            {content.confirmLabel ?? '확인'}
          </Button>
        </Group>
      </Modal>
    </ConfirmContext.Provider>
  );
}

export const useConfirm = () => useContext(ConfirmContext).confirm;

export const useConfirmOpen = () => useContext(ConfirmContext).open;
