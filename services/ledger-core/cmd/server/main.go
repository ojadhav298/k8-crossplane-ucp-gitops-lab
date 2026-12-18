package main

import (
	"encoding/json"
	"log"
	"net/http"
	"os"
	"sync"
)

type store struct {
	mu   sync.Mutex
	seen map[string]string
}

func main() {
	addr := os.Getenv("LISTEN_ADDR")
	if addr == "" {
		addr = ":8080"
	}
	s := &store{seen: make(map[string]string)}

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
		key := r.Header.Get("Idempotency-Key")
		if key == "" {
			http.Error(w, "missing Idempotency-Key", http.StatusBadRequest)
			return
		}
		s.mu.Lock()
		if existing, ok := s.seen[key]; ok {
			s.mu.Unlock()
			w.Header().Set("Content-Type", "application/json")
			_ = json.NewEncoder(w).Encode(map[string]any{"entry_id": existing, "duplicate": true})
			return
		}
		entryID := "entry-" + key
		s.seen[key] = entryID
		s.mu.Unlock()

		w.Header().Set("Content-Type", "application/json")
		_ = json.NewEncoder(w).Encode(map[string]any{"entry_id": entryID, "duplicate": false})
	})

	log.Printf("ledger-core listening on %s", addr)
	log.Fatal(http.ListenAndServe(addr, mux))
}
