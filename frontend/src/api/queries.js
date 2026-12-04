// 여러 화면이 함께 쓰는 서버 데이터 조회. 쿼리 키가 같으면 TanStack Query가 한 번만 불러와 나눠 쓴다.
import { useQuery } from '@tanstack/react-query';
import { request } from './client';

export function useProjectIssues(key, { enabled = true } = {}) {
  return useQuery({
    queryKey: ['issues', key],
    enabled: enabled && !!key,
    queryFn: () => request(`/projects/${key}/issues`),
  });
}

export function useStatuses(key) {
  return useQuery({
    queryKey: ['statuses', key],
    enabled: !!key,
    queryFn: () => request(`/projects/${key}/statuses`),
  });
}

export function useLabels(key) {
  return useQuery({
    queryKey: ['labels', key],
    enabled: !!key,
    queryFn: () => request(`/projects/${key}/labels`),
  });
}

export function useUsers({ enabled = true } = {}) {
  return useQuery({ queryKey: ['users'], enabled, queryFn: () => request('/users') });
}
