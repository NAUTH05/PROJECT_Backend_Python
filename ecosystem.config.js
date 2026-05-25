module.exports = {
  apps: [
    {
      name: "expense-manager-api",
      script: "venv/bin/uvicorn",
      args: "app.main:app --host 0.0.0.0 --port 8000 --workers 1",
      interpreter: "none",
      cwd: "./",
      env: {
        APP_ENV: "production",
      },
      env_production: {
        APP_ENV: "production",
        APP_DEBUG: "false",
      },
      watch: false,
      max_memory_restart: "512M",
      error_file: "logs/err.log",
      out_file: "logs/out.log",
      log_file: "logs/combined.log",
      time: true,
    },
  ],
};
