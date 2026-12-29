// Konfigurasi pm2. Jalankan: pm2 start ecosystem.config.js
//
// max_memory_restart adalah pagar, bukan target. Bot ini berjalan sekitar
// 130-180 MB; batas 400 MB berarti kenaikan tak wajar (kebocoran) berakhir
// dengan restart terkendali, bukan OOM killer yang mematikan proses di tengah
// penulisan SQLite.
module.exports = {
  apps: [
    {
      name: 'wa-bridge',
      script: 'index.js',
      cwd: __dirname,
      exec_mode: 'fork',
      instances: 1,
      autorestart: true,
      max_restarts: 20,
      min_uptime: '60s',
      restart_delay: 3000,
      max_memory_restart: '400M',
      kill_timeout: 8000,
      env: {
        NODE_ENV: 'production',
      },
    },
  ],
};
