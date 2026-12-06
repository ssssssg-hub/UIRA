// 프로젝트 사이드바와 좁은 화면 메뉴가 함께 쓰는 프로젝트 보기 목록.
import { Icon } from '../../ui';

export const PROJECT_VIEWS = [
  { view: 'timeline', label: '타임라인', icon: Icon.timeline },
  { view: 'board', label: '보드', icon: Icon.board },
  { view: 'list', label: '목록', icon: Icon.list },
];

export const SETTINGS_VIEW = { view: 'settings', label: '프로젝트 설정', icon: Icon.gear };
