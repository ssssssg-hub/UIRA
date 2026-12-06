// 앱 전체에 걸린 동작: 시작 화면, 마지막 화면·보기 기억, 테마, 단축키.
import { useEffect, useRef, useState } from 'react';
import { useMantineColorScheme } from '@mantine/core';
import { useQueryClient } from '@tanstack/react-query';
import { request } from '../api/client';
import { lastViewOf } from '../lib/projects';
import { readLocal, writeLocal } from '../lib/storage';
import { pathOf } from './routes';
import { isComposing } from '../lib/keyboard';

const LAST_PATH_KEY = 'tracker-last-path';
const DEFAULT_PREF = { pinned: false, position: 0, muted: false, last_view: 'board' };

// 프로젝트 주소에 보기가 없으면 마지막으로 본 보기로 연다
export function useOpenLastProjectView(route, prefs, navigate) {
  useEffect(() => {
    if (route.kind !== 'project' || route.view || !prefs) return;
    navigate(`/projects/${route.key}/${lastViewOf(prefs, route.key)}`, { replace: true });
  }, [route, prefs, navigate]);
}

// 프로젝트 보기를 바꾸면 서버에 기억한다(설정 화면 제외)
export function useRememberProjectView(page, prefs, currentProject) {
  const qc = useQueryClient();
  const saved = useRef('');
  useEffect(() => {
    if (
      page?.kind !== 'project' ||
      !page.view ||
      page.view === 'settings' ||
      !prefs ||
      !currentProject
    )
      return;
    const pref = prefs.find(p => p.key === page.key) ?? DEFAULT_PREF;
    const marker = `${page.key}:${page.view}`;
    if (pref.last_view === page.view || saved.current === marker) return;
    saved.current = marker;
    request(`/me/project-prefs/${page.key}`, {
      method: 'PUT',
      body: {
        pinned: pref.pinned,
        position: pref.position,
        muted: pref.muted,
        last_view: page.view,
      },
    }).then(
      () => qc.invalidateQueries({ queryKey: ['project-prefs'] }),
      () => {},
    );
  }, [page?.kind, page?.key, page?.view, prefs, currentProject]);
}

export function useThemeSetting(settings) {
  const { setColorScheme } = useMantineColorScheme();
  useEffect(() => {
    if (!settings) return;
    setColorScheme(settings.theme);
    // index.html이 첫 화면용으로 넣은 값을 지워 Mantine의 :root color-scheme이 테마를 따르게 한다
    document.documentElement.style.removeProperty('color-scheme');
  }, [settings?.theme, setColorScheme]);
}

// 첫 화면: 개인 설정의 시작 화면(내 업무·마지막 화면·지정 프로젝트). 이후에는 마지막 화면을 기억한다.
export function useStartScreen({ settings, projects, page, route, navigate }) {
  const [started, setStarted] = useState(false);
  useEffect(() => {
    if (started || !settings || !projects) return;
    setStarted(true);
    if (location.pathname !== '/') return;
    const saved = readLocal(LAST_PATH_KEY);
    if (settings.start_screen === 'project' && settings.start_project) {
      navigate(`/projects/${settings.start_project}`, { replace: true });
    } else if (settings.start_screen === 'last' && saved && saved !== '/') {
      navigate(saved, { replace: true });
    }
  }, [started, settings, projects, navigate]);
  useEffect(() => {
    if (!started || !page || route.kind === 'issue') return;
    writeLocal(LAST_PATH_KEY, pathOf(page));
  }, [started, page, route.kind]);
}

// 단축키 C(한글 자판 ㅊ): 이슈 만들기. 입력 중이거나 창이 열려 있으면 무시한다.
export function useCreateShortcut(onCreate) {
  useEffect(() => {
    function keydown(e) {
      if (isComposing(e) || e.ctrlKey || e.metaKey || e.altKey) return;
      if (/^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) || e.target.isContentEditable) return;
      if (document.querySelector('.mantine-Modal-content') || document.querySelector('.tour-layer'))
        return;
      if (e.key === 'c' || e.key === 'C' || e.key === 'ㅊ') {
        e.preventDefault();
        onCreate();
      }
    }
    window.addEventListener('keydown', keydown);
    return () => window.removeEventListener('keydown', keydown);
  }, []);
}

// 브라우저에 기억하는 켜고 끄기 값(예: 사이드바 접힘)
export function useLocalFlag(key) {
  const [value, setValue] = useState(() => readLocal(key) === '1');
  useEffect(() => {
    writeLocal(key, value ? '1' : '0');
  }, [key, value]);
  return [value, setValue];
}
