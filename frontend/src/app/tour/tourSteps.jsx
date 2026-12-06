// 사용법 안내의 단계: 짚을 화면 요소(target), 제목, 설명, 이동할 주소(route).
import React from 'react';
import { Lozenge, TypeIcon } from '../../ui';

const TypeLine = ({ type, children }) => (
  <div style={{ display: 'flex', gap: 8, alignItems: 'flex-start', marginTop: 6 }}>
    <span style={{ marginTop: 2 }}>
      <TypeIcon type={type} />
    </span>
    <span>{children}</span>
  </div>
);

// project: 안내에 쓸 프로젝트(없으면 프로젝트 화면 단계는 건너뛴다)
export default function buildSteps(project) {
  const board = project ? `/projects/${project.key}/board` : null;
  return [
    {
      title: '업무 관리 도구에 오신 것을 환영합니다',
      body: (
        <>
          할 일을 등록하고, 누가 무엇을 하고 있는지 함께 보는 도구입니다. 1분이면 기본 사용법을 익힐
          수 있어요. 화면의 버튼을 차례로 짚어 드릴게요.
        </>
      ),
      route: '/',
    },
    {
      target: '[data-tour="nav-projects"]',
      title: '프로젝트를 고릅니다',
      body: (
        <>
          프로젝트는 팀이나 업무 영역(예: 개발, 운영)입니다. 여기서 프로젝트를 열거나 새로 만듭니다.
          모든 할 일은 프로젝트 안에 등록됩니다.
        </>
      ),
      route: '/',
    },
    {
      target: '[data-tour="create"]',
      title: '할 일은 "만들기"로 등록합니다',
      body: (
        <>
          누르면 등록 창이 열립니다(단축키 <b>C</b>). 할 일의 크기에 따라 유형을 고르세요.
          <TypeLine type="epic">
            <b>에픽</b> — 몇 주 걸리는 큰 목표. 여러 작업을 묶습니다.
          </TypeLine>
          <TypeLine type="task">
            <b>작업</b> — 해야 할 일 하나. 가장 많이 씁니다.
          </TypeLine>
          <TypeLine type="bug">
            <b>버그</b> — 고쳐야 할 문제.
          </TypeLine>
          <TypeLine type="subtask">
            <b>하위 작업</b> — 작업을 더 잘게 나눈 단계.
          </TypeLine>
          <div style={{ marginTop: 6 }}>
            잘 모르겠으면 <b>작업</b>으로 만들면 됩니다.
          </div>
        </>
      ),
      route: '/',
    },
    board && {
      target: '[data-tour="sidebar"]',
      title: '같은 할 일을 여러 방식으로 봅니다',
      body: (
        <>
          <b>보드</b>는 진행 상태별 카드, <b>목록</b>은 표, <b>타임라인</b>은 기간 막대로 보여
          줍니다. 내용은 모두 같고 보는 방식만 다릅니다.
        </>
      ),
      route: board,
      placement: 'right',
    },
    board && {
      target: '.board-column',
      title: '카드를 끌어서 상태를 바꿉니다',
      body: (
        <>
          열이 곧 진행 상태입니다. 카드를 잡아 옆 열로 옮기면 <Lozenge>할 일</Lozenge> →{' '}
          <Lozenge tone="progress">진행 중</Lozenge> → <Lozenge tone="done">완료</Lozenge> 처럼
          상태가 바뀌고 팀원 화면에도 바로 반영됩니다.
        </>
      ),
      route: board,
      placement: 'right',
    },
    board && {
      target: '.board-column[data-first] .column-create',
      title: '열 아래에서 바로 만들 수도 있습니다',
      body: (
        <>
          제목만 입력하고 Enter를 누르면 그 열에 바로 등록됩니다. 담당자나 기한 같은 나머지는 나중에
          채워도 됩니다.
        </>
      ),
      route: board,
      placement: 'right',
    },
    board && {
      target: '.board-card',
      title: '카드를 누르면 자세히 봅니다',
      body: (
        <>
          설명, 댓글, 첨부를 남기고 오른쪽에서 상태·담당자·기한을 바꿉니다. 바꾸는 즉시 자동
          저장되니 저장 버튼을 찾지 않아도 됩니다. 댓글에 <b>@아이디</b>를 쓰면 그 사람에게 알림이
          갑니다.
        </>
      ),
      route: board,
      placement: 'right',
      optional: true,
    },
    board && {
      target: '[data-tour="toolbar"]',
      title: '원하는 것만 걸러 봅니다',
      body: (
        <>
          팀원 얼굴을 누르면 그 사람의 일만, 에픽이나 유형으로도 걸러 볼 수 있습니다. 오른쪽{' '}
          <b>그룹 기준</b>으로 에픽별·담당자별 줄로 나눠 볼 수도 있습니다.
        </>
      ),
      route: board,
    },
    {
      target: '[data-tour="nav-home"]',
      title: '내 할 일은 "내 업무"에 모입니다',
      body: (
        <>나에게 맡겨진 일 중 끝나지 않은 것을 한곳에서 봅니다. 출근하면 여기부터 확인하세요.</>
      ),
      route: '/',
    },
    {
      target: '[data-tour="notifications"]',
      title: '알림을 확인합니다',
      body: (
        <>
          누가 나를 담당자로 지정하거나 댓글에서 언급하면 여기에 숫자가 뜹니다. 기한이 다가와도 알려
          드립니다.
        </>
      ),
      route: '/',
    },
    {
      target: '[data-tour="search"]',
      title: '찾을 때는 검색',
      body: (
        <>
          이슈 번호(예: DEV-12)나 제목 일부로 바로 찾습니다. 어디서든 <b>Ctrl K</b>나 <b>/</b> 키로
          검색창으로 갑니다.
        </>
      ),
      route: '/',
    },
    {
      target: '[data-tour="nav-calendar"]',
      title: '일정은 캘린더에서',
      body: (
        <>
          회의나 휴가 같은 일정을 등록하고, 이슈의 시작일~기한도 막대로 함께 봅니다. 등록한 일정은
          팀 모두에게 보입니다.
        </>
      ),
      route: '/',
    },
    {
      target: '[data-tour="help"]',
      title: '다 봤습니다',
      body: (
        <>
          이 안내는 언제든 왼쪽 아래 <b>사용법</b> 버튼으로 다시 볼 수 있습니다. 테마나 알림 설정은
          오른쪽 위 <b>설정(톱니바퀴) → 개인 설정</b>에 있습니다.
        </>
      ),
      route: '/',
    },
  ].filter(Boolean);
}
