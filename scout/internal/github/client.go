package github

import (
	"context"
	"net/http"
	"sync"
	"time"

	"github.com/google/go-github/v64/github"
)

type Client struct {
	client    *github.Client
	rateLimit *RateLimiter
	etagCache *ETagCache
}

type RateLimiter struct {
	tokens    int
	maxTokens int
	refillAt  time.Time
	mu        sync.Mutex
}

type ETagCache struct {
	etags map[string]string
	mu    sync.RWMutex
}

func NewClient(token string) *Client {
	httpClient := &http.Client{}
	client := github.NewClient(httpClient)
	client = client.WithAuthToken(token)

	rateLimit := &RateLimiter{
		tokens:    5000,
		maxTokens: 5000,
		refillAt:  time.Now().Add(time.Hour),
	}

	return &Client{
		client:    client,
		rateLimit: rateLimit,
		etagCache: &ETagCache{etags: make(map[string]string)},
	}
}

func (r *RateLimiter) Allow() bool {
	r.mu.Lock()
	defer r.mu.Unlock()

	now := time.Now()
	if now.After(r.refillAt) {
		r.tokens = r.maxTokens
		r.refillAt = now.Add(time.Hour)
	}

	if r.tokens > 0 {
		r.tokens--
		return true
	}
	return false
}

func (r *RateLimiter) WaitForToken(ctx context.Context) error {
	for {
		if r.Allow() {
			return nil
		}
		select {
		case <-ctx.Done():
			return ctx.Err()
		case <-time.After(10 * time.Second):
		}
	}
}

func (e *ETagCache) Get(repo string) string {
	e.mu.RLock()
	defer e.mu.RUnlock()
	return e.etags[repo]
}

func (e *ETagCache) Set(repo, etag string) {
	e.mu.Lock()
	defer e.mu.Unlock()
	e.etags[repo] = etag
}

func (c *Client) GetFailedRuns(ctx context.Context, owner, repo string) ([]*github.WorkflowRun, *github.Response, error) {
	if err := c.rateLimit.WaitForToken(ctx); err != nil {
		return nil, nil, err
	}

	opts := &github.ListWorkflowRunsOptions{
		Status: "failure",
		ListOptions: github.ListOptions{
			PerPage: 30,
		},
	}

	runs, resp, err := c.client.Actions.ListRepositoryWorkflowRuns(ctx, owner, repo, opts)
	if err != nil {
		return nil, resp, err
	}

	return runs.WorkflowRuns, resp, nil
}

func (c *Client) GetRunJobs(ctx context.Context, owner, repo string, runID int64) ([]*github.WorkflowJob, error) {
	if err := c.rateLimit.WaitForToken(ctx); err != nil {
		return nil, err
	}

	jobs, _, err := c.client.Actions.ListWorkflowJobs(ctx, owner, repo, runID, &github.ListWorkflowJobsOptions{
		ListOptions: github.ListOptions{PerPage: 100},
	})
	if err != nil {
		return nil, err
	}

	return jobs.Jobs, nil
}

func ParseRepo(fullName string) (owner, repo string) {
	for i := len(fullName) - 1; i >= 0; i-- {
		if fullName[i] == '/' {
			return fullName[:i], fullName[i+1:]
		}
	}
	return "", fullName
}