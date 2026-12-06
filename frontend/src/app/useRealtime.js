import { useEffect, useRef, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
const UI_VERSION = '0.1.0';
export default function useRealtime(enabled, project, issueId, isEditing) {
  const qc = useQueryClient();
  const socket = useRef(null);
  const projectRef = useRef(project);
  const issueRef = useRef(issueId);
  const editingRef = useRef(isEditing);
  const [online, setOnline] = useState(false);
  const [outdated, setOutdated] = useState(false);
  const [presence, setPresence] = useState({});
  projectRef.current = project;
  issueRef.current = issueId;
  editingRef.current = isEditing;
  function send(data) {
    if (socket.current?.readyState === WebSocket.OPEN) socket.current.send(JSON.stringify(data));
  }
  useEffect(() => {
    if (!enabled) return;
    let active = true;
    let timer = null;
    let delay = 1000;
    let ws;
    function connect() {
      if (!active) return;
      const scheme = location.protocol === 'https:' ? 'wss' : 'ws';
      ws = new WebSocket(`${scheme}://${location.host}/ws`);
      socket.current = ws;
      ws.onopen = () => {
        if (!active) return;
        setOnline(true);
        delay = 1000;
        qc.invalidateQueries();
        send({ type: 'view.project', key: projectRef.current || null });
        send({ type: 'view.issue', id: issueRef.current || null });
        if (issueRef.current) {
          send({ type: 'issue.presence', id: issueRef.current });
          if (editingRef.current)
            send({ type: 'issue.editing', id: issueRef.current, active: true });
        }
      };
      ws.onmessage = event => {
        let data;
        try {
          data = JSON.parse(event.data);
        } catch {
          return;
        }
        if (data.type === 'hello') {
          setOutdated(data.version !== UI_VERSION);
          return;
        }
        if (data.type === 'issue.editing') {
          setPresence(old => ({ ...old, [data.id]: data.editors ?? [] }));
          return;
        }
        if (data.type === 'identity.changed') {
          qc.invalidateQueries({ queryKey: ['me'] });
          qc.invalidateQueries({ queryKey: ['users'] });
          return;
        }
        if (data.type === 'settings.changed') {
          qc.invalidateQueries({ queryKey: ['settings'] });
          qc.invalidateQueries({ queryKey: ['my-work'] });
          qc.invalidateQueries({ queryKey: ['project-prefs'] });
          return;
        }
        if (data.type === 'notification.created') {
          qc.invalidateQueries({ queryKey: ['notifications'] });
          return;
        }
        if (data.type === 'aggregate.changed') {
          for (const key of ['my-work', 'calendar', 'trash', 'search'])
            qc.invalidateQueries({ queryKey: [key] });
          return;
        }
        if (data.type === 'event.changed') {
          qc.invalidateQueries({ queryKey: ['calendar'] });
          return;
        }
        for (const key of [
          'issues',
          'issue',
          'my-work',
          'projects',
          'statuses',
          'labels',
          'issue-labels',
          'comments',
          'checklist',
          'attachments',
          'activity',
          'trash',
          'calendar',
          'search',
          'users',
        ])
          qc.invalidateQueries({ queryKey: [key] });
      };
      ws.onclose = event => {
        if (!active) return;
        if (event.code === 1008) qc.invalidateQueries({ queryKey: ['me'] });
        socket.current = null;
        setOnline(false);
        setPresence({});
        timer = setTimeout(connect, delay);
        delay = Math.min(delay * 2, 30000);
      };
      ws.onerror = () => ws.close();
    }
    connect();
    return () => {
      active = false;
      clearTimeout(timer);
      socket.current = null;
      ws?.close();
      setOnline(false);
    };
  }, [enabled, qc]);
  useEffect(() => {
    send({ type: 'view.project', key: project || null });
  }, [project]);
  useEffect(() => {
    send({ type: 'view.issue', id: issueId || null });
    if (issueId) send({ type: 'issue.presence', id: issueId });
    send({ type: 'issue.editing', id: issueId, active: !!issueId && isEditing });
  }, [issueId, isEditing]);
  return { online, outdated, editors: presence[issueId] ?? [] };
}
