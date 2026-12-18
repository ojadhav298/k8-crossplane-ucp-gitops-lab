package main

import (
	"bytes"
	"io"
	"log"
	"net/http"
	"os"
	"time"
)

func main() {
	addr := os.Getenv("LISTEN_ADDR")
	if addr == "" {
		addr = ":8081"
	}
	ledgerURL := os.Getenv("LEDGER_CORE_URL")
	if ledgerURL == "" {
		ledgerURL = "http://ledger-core:8080"
	}

	client := &http.Client{Timeout: 3 * time.Second}
	mux := http.NewServeMux()

	mux.HandleFunc("/healthz", func(w http.ResponseWriter, _ *http.Request) {
		w.WriteHeader(http.StatusOK)
		_, _ = w.Write([]byte("ok"))
	})

	mux.HandleFunc("/v1/entries", func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodPost {
			w.WriteHeader(http.StatusMethodNotAllowed)
			return
		}
		body, err := io.ReadAll(r.Body)
		if err != nil {
			http.Error(w, "invalid body", http.StatusBadRequest)
			return
		}
		req, err := http.NewRequestWithContext(r.Context(), http.MethodPost, ledgerURL+"/v1/entries", bytes.NewReader(body))
		if err != nil {
			http.Error(w, "upstream request build failed", http.StatusInternalServerError)
			return
		}
		req.Header.Set("Content-Type", "application/json")
		if key := r.Header.Get("Idempotency-Key"); key != "" {
			req.Header.Set("Idempotency-Key", key)
		}

		resp, err := client.Do(req)
		if err != nil {
			http.Error(w, "ledger-core unavailable", http.StatusBadGateway)
			return
		}
		defer resp.Body.Close()

		w.Header().Set("Content-Type", "application/json")
		w.WriteHeader(resp.StatusCode)
		_, _ = io.Copy(w, resp.Body)
	})

	log.Printf("edge-gateway listening on %s -> %s", addr, ledgerURL)
	log.Fatal(http.ListenAndServe(addr, mux))
}
