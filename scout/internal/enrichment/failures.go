package enrichment

import (
	"time"

	"github.com/google/go-github/v64/github"
)

type FailingStep struct {
	Name       string `json:"name"`
	Status     string `json:"status"`
	Conclusion string `json:"conclusion,omitempty"`
	Number     int64  `json:"number"`
	ID         int64  `json:"id"`
	URL        string `json:"url"`
}

type FailurePayload struct {
	Repo          string         `json:"repo"`
	RunID         int64          `json:"run_id"`
	RunURL        string         `json:"run_url"`
	HeadSHA       string         `json:"head_sha"`
	HeadBranch    string         `json:"head_branch"`
	WorkflowName  string         `json:"workflow_name,omitempty"`
	RunnerLabels  []string       `json:"runner_labels"`
	FailingSteps  []FailingStep  `json:"failing_steps"`
	RunStartedAt  time.Time      `json:"run_started_at"`
	Timestamp     time.Time      `json:"timestamp"`
}

func BuildPayload(owner, repo string, run *github.WorkflowRun, jobs []*github.WorkflowJob) *FailurePayload {
	var failingSteps []FailingStep
	var runnerLabels []string

	for _, job := range jobs {
		if job.Conclusion != nil && *job.Conclusion == "failure" {
step := FailingStep{
			Name:       job.GetName(),
			Status:     job.GetStatus(),
			Conclusion: job.GetConclusion(),
			Number:     job.GetRunAttempt(),
			ID:         job.GetID(),
			URL:        job.GetHTMLURL(),
		}
			failingSteps = append(failingSteps, step)
		}

		if len(job.Labels) > 0 {
			runnerLabels = append(runnerLabels, job.Labels...)
		}
	}

	if len(failingSteps) == 0 {
		return nil
	}

	uniqueLabels := uniqueStrings(runnerLabels)

	return &FailurePayload{
		Repo:         owner + "/" + repo,
		RunID:        run.GetID(),
		RunURL:       run.GetHTMLURL(),
		HeadSHA:      run.GetHeadSHA(),
		HeadBranch:   run.GetHeadBranch(),
		WorkflowName: run.GetName(),
		RunnerLabels: uniqueLabels,
		FailingSteps: failingSteps,
		RunStartedAt: run.GetCreatedAt().Time,
		Timestamp:    time.Now().UTC(),
	}
}

func uniqueStrings(input []string) []string {
	seen := make(map[string]bool)
	result := []string{}
	for _, s := range input {
		if !seen[s] {
			seen[s] = true
			result = append(result, s)
		}
	}
	return result
}