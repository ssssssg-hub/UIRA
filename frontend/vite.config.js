import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// 라이브러리를 묶음별로 나눠 한 파일이 500 kB를 넘지 않게 한다.
// 라이브러리 묶음은 앱 코드가 바뀌어도 이름이 그대로라 브라우저 캐시를 다시 쓴다.
const vendorChunks = {
  react: ['react', 'react-dom', 'scheduler'],
  mantine: [
    '@mantine/core',
    '@mantine/hooks',
    '@mantine/notifications',
    '@floating-ui',
    'react-remove-scroll',
    'react-textarea-autosize',
    'clsx',
  ],
  query: ['@tanstack'],
  dnd: ['@dnd-kit'],
};

export default defineConfig({
  plugins: [react()],
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (!id.includes('node_modules')) return undefined;
          for (const [name, packages] of Object.entries(vendorChunks)) {
            if (
              packages.some(
                p => id.includes(`/node_modules/${p}/`) || id.includes(`/node_modules/${p}`),
              )
            )
              return `vendor-${name}`;
          }
          return undefined;
        },
      },
    },
  },
  server: {
    proxy: { '/api': 'http://127.0.0.1:8000', '/ws': { target: 'ws://127.0.0.1:8000', ws: true } },
  },
});
