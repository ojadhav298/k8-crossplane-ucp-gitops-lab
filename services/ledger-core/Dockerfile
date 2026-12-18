FROM --platform=linux/arm64 golang:1.23-alpine AS build
WORKDIR /src
COPY go.mod ./
COPY cmd/ ./cmd/
RUN CGO_ENABLED=0 GOOS=linux GOARCH=arm64 go build -o /out/ledger-core ./cmd/server

FROM --platform=linux/arm64 alpine:3.20
RUN adduser -D -u 10001 appuser
USER 10001
COPY --from=build /out/ledger-core /ledger-core
EXPOSE 8080
ENTRYPOINT ["/ledger-core"]
