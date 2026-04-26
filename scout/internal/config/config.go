package config

import (
	"os"
	"time"
)

type Config struct {
	GitHubToken   string
	RedisURL     string
	RedisQueue   string
	PollInterval time.Duration
}

var MonitoredRepos = []string{
	"kubernetes/kubernetes",
	"facebook/react",
	"rust-lang/rust",
	"vercel/next.js",
	"microsoft/vscode",
	"nodejs/node",
	"tensorflow/tensorflow",
	"python/cpython",
	"golang/go",
	"grafana/grafana",
	"hashicorp/terraform",
	"docker/cli",
	"prometheus/prometheus",
	"istio/istio",
	"elastic/elasticsearch",
	"flutter/flutter",
	"ansible/ansible",
	"grafana/loki",
}

func Load() *Config {
	pollInterval := os.Getenv("POLL_INTERVAL")
	if pollInterval == "" {
		pollInterval = "30s"
	}

	interval, err := time.ParseDuration(pollInterval)
	if err != nil {
		interval = 30 * time.Second
	}

	return &Config{
		GitHubToken: os.Getenv("GITHUB_TOKEN"),
		RedisURL:    getEnvOrDefault("REDIS_URL", "redis://redis:6379"),
		RedisQueue:  getEnvOrDefault("REDIS_QUEUE", "scout:failures"),
		PollInterval: interval,
	}
}

func getEnvOrDefault(key, defaultValue string) string {
	if value := os.Getenv(key); value != "" {
		return value
	}
	return defaultValue
}