// 화면 진입점: 테마·데이터 캐시·알림 제공자를 두르고 App을 띄운다.
import React from 'react';
import { createRoot } from 'react-dom/client';
import { MantineProvider } from '@mantine/core';
import { Notifications } from '@mantine/notifications';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import '@mantine/core/styles.css';
import '@mantine/notifications/styles.css';
import './fonts/fonts.css';
import './styles/index.css';
import App from './app/App';
import { ConfirmProvider } from './ui';
import { theme, themeVariables } from './theme';

const client = new QueryClient();

createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <MantineProvider theme={theme} cssVariablesResolver={themeVariables}>
      <QueryClientProvider client={client}>
        <ConfirmProvider>
          <Notifications position="bottom-right" />
          <App />
        </ConfirmProvider>
      </QueryClientProvider>
    </MantineProvider>
  </React.StrictMode>,
);
