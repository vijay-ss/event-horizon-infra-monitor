FROM golang:1.21-alpine AS builder

WORKDIR /app

COPY go.mod go.sum ./
RUN go mod download

COPY . .
RUN CGO_ENABLED=0 GOOS=linux go build -o /scout ./cmd/scout

FROM alpine:3.19

RUN apk --no-cache add ca-certificates

WORKDIR /app

COPY --from=builder /scout .

ENV GITHUB_TOKEN="" \
    REDIS_URL="redis://redis:6379" \
    REDIS_QUEUE="scout:failures" \
    POLL_INTERVAL="30s"

CMD ["./scout"]