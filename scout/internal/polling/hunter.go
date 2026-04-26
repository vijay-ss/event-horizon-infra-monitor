package polling

import (
	"context"
	"log"
	"time"

	"github.com/event-horizon/scout/internal/config"
	"github.com/event-horizon/scout/internal/enrichment"
	"github.com/event-horizon/scout/internal/github"
	"github.com/event-horizon/scout/internal/redis"
)

type Hunter struct {
	client   *github.Client
	redis    *redis.Publisher
	config   *config.Config
	stopChan chan struct{}
}

func NewHunter(client *github.Client, redisPublisher *redis.Publisher, cfg *config.Config) *Hunter {
	return &Hunter{
		client:   client,
		redis:    redisPublisher,
		config:   cfg,
		stopChan: make(chan struct{}),
	}
}

func (h *Hunter) Start(ctx context.Context) {
	ticker := time.NewTicker(h.config.PollInterval)
	defer ticker.Stop()

	log.Printf("[Hunter] Starting active hunter with %d repos, polling every %v",
		len(config.MonitoredRepos), h.config.PollInterval)

	h.pollOnce(ctx)

	for {
		select {
		case <-ticker.C:
			h.pollOnce(ctx)
		case <-h.stopChan:
			log.Printf("[Hunter] Stopped")
			return
		case <-ctx.Done():
			log.Printf("[Hunter] Context cancelled, stopping")
			return
		}
	}
}

func (h *Hunter) pollOnce(ctx context.Context) {
	for _, fullRepo := range config.MonitoredRepos {
		owner, repo := github.ParseRepo(fullRepo)
		log.Printf("[Hunter] Polling %s/%s", owner, repo)

		failedRuns, _, err := h.client.GetFailedRuns(ctx, owner, repo)
		if err != nil {
			log.Printf("[Hunter] Error fetching runs for %s/%s: %v", owner, repo, err)
			continue
		}

		if len(failedRuns) == 0 {
			continue
		}

		log.Printf("[Hunter] Found %d failed runs for %s/%s", len(failedRuns), owner, repo)

		for _, run := range failedRuns {
			runID := run.GetID()
			jobs, err := h.client.GetRunJobs(ctx, owner, repo, runID)
			if err != nil {
				log.Printf("[Hunter] Error fetching jobs for run %d: %v", runID, err)
				continue
			}

			payload := enrichment.BuildPayload(owner, repo, run, jobs)
			if payload != nil {
				if err := h.redis.Publish(ctx, payload); err != nil {
					log.Printf("[Hunter] Error publishing payload: %v", err)
				} else {
					log.Printf("[Hunter] Published: %s/%s run=%d workflow=%s step=%s",
					owner, repo, payload.RunID, payload.WorkflowName, payload.FailingSteps[0].Name)
				}
			}
		}
	}
	log.Printf("[Hunter] Poll cycle complete: %s", time.Now().Format(time.RFC3339))
}

func (h *Hunter) Stop() {
	close(h.stopChan)
}

func HunterMain() {
	ctx := context.Background()
	cfg := config.Load()

	if cfg.GitHubToken == "" {
		log.Fatal("[Hunter] GITHUB_TOKEN is required")
	}

	redisClient, err := redis.NewPublisher(cfg.RedisURL)
	if err != nil {
		log.Fatalf("[Hunter] Failed to connect to Redis: %v", err)
	}
	defer redisClient.Close()

	log.Printf("[Hunter] Connected to Redis at %s", cfg.RedisURL)

	ghClient := github.NewClient(cfg.GitHubToken)
	hunter := NewHunter(ghClient, redisClient, cfg)

	log.Printf("[Hunter] Starting The Scout...")
	hunter.Start(ctx)
}