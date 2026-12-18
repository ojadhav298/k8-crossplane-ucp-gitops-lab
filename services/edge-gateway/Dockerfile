ARG TARGETPLATFORM=linux/arm64
FROM --platform=${TARGETPLATFORM} golang:1.23-alpine AS build
WORKDIR /src
COPY go.mod ./
COPY cmd/ ./cmd/
RUN CGO_ENABLED=0 GOOS=linux GOARCH=arm64 go build -o /out/edge-gateway ./cmd/server

ARG TARGETPLATFORM=linux/arm64
FROM --platform=${TARGETPLATFORM} alpine:3.20
RUN adduser -D -u 10001 appuser
USER 10001
COPY --from=build /out/edge-gateway /edge-gateway
EXPOSE 8081
ENTRYPOINT ["/edge-gateway"]
