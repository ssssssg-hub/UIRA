// 말풍선 사용법 안내. 화면 왼쪽 맨 아래의 "사용법" 버튼으로 연다(자동으로 뜨지 않는다).
// 실제 화면의 버튼을 차례로 밝게 짚고, 옆에 짧은 설명을 띄운다. 대상이 화면에 없으면 그 단계는 건너뛴다.
import React, { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { Button, Group, Text } from '@mantine/core';
import buildSteps from './tourSteps';

const PAD = 6;
const visibleRect = el => {
  if (!el) return null;
  const r = el.getBoundingClientRect();
  return r.width > 0 && r.height > 0 ? r : null;
};

export default function Tour({ opened, onClose, navigate, project }) {
  const [index, setIndex] = useState(0);
  const [rect, setRect] = useState(null);
  const [ready, setReady] = useState(false);
  const [bubbleSize, setBubbleSize] = useState({ w: 360, h: 200 });
  const direction = useRef(1);
  const bubble = useRef(null);
  const steps = useRef([]);
  if (opened && (index === 0 || !steps.current.length)) steps.current = buildSteps(project);
  const step = steps.current[index];
  const last = index === steps.current.length - 1;

  const finish = useCallback(() => {
    setIndex(0);
    setRect(null);
    setReady(false);
    onClose();
  }, [onClose]);
  const go = useCallback(delta => {
    direction.current = delta;
    setReady(false);
    setIndex(i => Math.min(Math.max(i + delta, 0), steps.current.length - 1));
  }, []);

  // 단계마다 필요한 화면으로 이동하고, 대상이 나타날 때까지 잠시 기다린다.
  useEffect(() => {
    if (!opened || !step) return;
    if (step.route && location.pathname !== step.route) navigate(step.route);
    if (!step.target) {
      setRect(null);
      setReady(true);
      return;
    }
    let tries = 0;
    let timer;
    const find = () => {
      const el = document.querySelector(step.target);
      const r = visibleRect(el);
      if (r) {
        el.scrollIntoView({ block: 'nearest', inline: 'nearest' });
        setRect(visibleRect(el));
        setReady(true);
        return;
      }
      if (++tries > 25) {
        // 약 2.5초 동안 없으면 이 단계를 건너뛴다(좁은 화면, 카드 없음 등)
        const next = index + direction.current;
        if (next >= 0 && next < steps.current.length) setIndex(next);
        else finish();
        return;
      }
      timer = setTimeout(find, 100);
    };
    find();
    return () => clearTimeout(timer);
  }, [opened, index]);

  // 창 크기나 스크롤이 바뀌면 위치를 다시 잡는다.
  useEffect(() => {
    if (!opened || !step?.target) return;
    const update = () => setRect(visibleRect(document.querySelector(step.target)));
    window.addEventListener('resize', update);
    window.addEventListener('scroll', update, true);
    return () => {
      window.removeEventListener('resize', update);
      window.removeEventListener('scroll', update, true);
    };
  }, [opened, index]);

  useLayoutEffect(() => {
    if (bubble.current) {
      const r = bubble.current.getBoundingClientRect();
      if (Math.abs(r.width - bubbleSize.w) > 1 || Math.abs(r.height - bubbleSize.h) > 1)
        setBubbleSize({ w: r.width, h: r.height });
    }
  });

  useEffect(() => {
    if (!opened) return;
    const key = e => {
      if (e.key === 'Escape') {
        e.preventDefault();
        e.stopPropagation();
        finish();
      } else if (e.key === 'ArrowRight' || e.key === 'Enter') {
        e.preventDefault();
        if (last) finish();
        else go(1);
      } else if (e.key === 'ArrowLeft') {
        e.preventDefault();
        if (index > 0) go(-1);
      }
    };
    window.addEventListener('keydown', key, true);
    return () => window.removeEventListener('keydown', key, true);
  }, [opened, index, last, finish, go]);

  if (!opened || !step) return null;

  // 말풍선 위치: 대상의 아래(또는 지정 방향), 공간이 없으면 반대쪽. 화면 밖으로 나가지 않게 맞춘다.
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const gap = 14;
  const margin = 12;
  const w = Math.min(380, vw - margin * 2);
  const h = bubbleSize.h;
  let top;
  let left;
  let arrow = null;
  if (!rect) {
    top = Math.max(margin, vh / 2 - h / 2);
    left = vw / 2 - w / 2;
  } else {
    const right = step.placement === 'right' && rect.right + gap + w + margin <= vw;
    if (right) {
      left = rect.right + gap;
      top = Math.min(Math.max(margin, rect.top), vh - h - margin);
      arrow = 'left';
    } else if (rect.bottom + gap + h + margin <= vh) {
      top = rect.bottom + gap;
      left = rect.left + rect.width / 2 - w / 2;
      arrow = 'top';
    } else {
      top = Math.max(margin, rect.top - gap - h);
      left = rect.left + rect.width / 2 - w / 2;
      arrow = 'bottom';
    }
    left = Math.min(Math.max(margin, left), vw - w - margin);
  }
  const arrowStyle =
    rect && arrow === 'top'
      ? { top: -6, left: Math.min(Math.max(16, rect.left + rect.width / 2 - left - 6), w - 28) }
      : rect && arrow === 'bottom'
        ? {
            bottom: -6,
            left: Math.min(Math.max(16, rect.left + rect.width / 2 - left - 6), w - 28),
          }
        : rect && arrow === 'left'
          ? {
              left: -6,
              top: Math.min(
                Math.max(16, rect.top + Math.min(rect.height, 80) / 2 - top - 6),
                h - 28,
              ),
            }
          : null;

  return createPortal(
    <div
      className="tour-layer"
      role="dialog"
      aria-modal="true"
      aria-label={`사용법 안내 ${index + 1}/${steps.current.length}: ${step.title}`}
    >
      <div className="tour-blocker" onClick={e => e.stopPropagation()} />
      {rect ? (
        <div
          className="tour-spot"
          style={{
            top: rect.top - PAD,
            left: rect.left - PAD,
            width: rect.width + PAD * 2,
            height: rect.height + PAD * 2,
          }}
        />
      ) : (
        <div className="tour-dim" />
      )}
      <div
        ref={bubble}
        className="tour-bubble"
        data-ready={ready || undefined}
        style={{ top, left, width: w }}
      >
        {arrowStyle && <span className="tour-arrow" style={arrowStyle} />}
        <Text size="xs" c="dimmed" fw={600} mb={4}>
          사용법 안내 · {index + 1} / {steps.current.length}
        </Text>
        <Text fw={650} size="md" mb={6}>
          {step.title}
        </Text>
        <div className="tour-body">{step.body}</div>
        <div className="tour-progress" aria-hidden="true">
          {steps.current.map((_, i) => (
            <span
              key={i}
              data-active={i === index || undefined}
              data-done={i < index || undefined}
            />
          ))}
        </div>
        <Group justify="space-between" mt="sm">
          <Button variant="subtle" color="gray" size="xs" onClick={finish}>
            {last ? '닫기' : '건너뛰기'}
          </Button>
          <Group gap={6}>
            {index > 0 && (
              <Button variant="default" size="xs" onClick={() => go(-1)}>
                이전
              </Button>
            )}
            <Button size="xs" onClick={() => (last ? finish() : go(1))} data-autofocus>
              {index === 0 ? '시작하기' : last ? '마치기' : '다음'}
            </Button>
          </Group>
        </Group>
      </div>
    </div>,
    document.body,
  );
}
