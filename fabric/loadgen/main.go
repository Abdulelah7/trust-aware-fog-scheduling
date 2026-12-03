// Load generator and functional tester for the trust chaincode.
// Measures endorsement latency, submit (ordering hand-off) time and
// end-to-end commit latency per transaction via the Fabric Gateway.
package main

import (
	"crypto/x509"
	"encoding/csv"
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"path/filepath"
	"strconv"
	"sync"
	"sync/atomic"
	"time"

	"github.com/hyperledger/fabric-gateway/pkg/client"
	"github.com/hyperledger/fabric-gateway/pkg/identity"
	"google.golang.org/grpc"
	"google.golang.org/grpc/credentials"
)

// O is the peer-organization folder of the test network (set FABRIC_HOME; default $HOME/fabric).
var O = func() string {
	h := os.Getenv("FABRIC_HOME")
	if h == "" {
		h = filepath.Join(os.Getenv("HOME"), "fabric")
	}
	return filepath.Join(h, "net", "organizations", "peerOrganizations")
}()

func connect(org int) (*client.Gateway, *grpc.ClientConn) {
	dom := fmt.Sprintf("org%d.example.com", org)
	port := 7051 + (org-1)*2000
	ca, _ := os.ReadFile(filepath.Join(O, dom, "peers", "peer0."+dom, "tls", "ca.crt"))
	pool := x509.NewCertPool()
	pool.AppendCertsFromPEM(ca)
	conn, err := grpc.NewClient(fmt.Sprintf("127.0.0.1:%d", port),
		grpc.WithTransportCredentials(credentials.NewClientTLSFromCert(pool, "peer0."+dom)))
	if err != nil {
		panic(err)
	}
	u := filepath.Join(O, dom, "users", "User1@"+dom, "msp")
	certPEM, _ := os.ReadFile(filepath.Join(u, "signcerts", "User1@"+dom+"-cert.pem"))
	cert, err := identity.CertificateFromPEM(certPEM)
	if err != nil {
		panic(err)
	}
	id, _ := identity.NewX509Identity(fmt.Sprintf("Org%dMSP", org), cert)
	keys, _ := os.ReadDir(filepath.Join(u, "keystore"))
	keyPEM, _ := os.ReadFile(filepath.Join(u, "keystore", keys[0].Name()))
	pk, _ := identity.PrivateKeyFromPEM(keyPEM)
	sign, _ := identity.NewPrivateKeySign(pk)
	gw, err := client.Connect(id, client.WithSign(sign), client.WithClientConnection(conn),
		client.WithEvaluateTimeout(30*time.Second), client.WithEndorseTimeout(30*time.Second),
		client.WithSubmitTimeout(30*time.Second), client.WithCommitStatusTimeout(5*time.Minute))
	if err != nil {
		panic(err)
	}
	return gw, conn
}

type rec struct {
	fn                        string
	start                     time.Time
	endorse, submit, commit   float64 // ms
	code                      string
	ok                        bool
}

func run(c *client.Contract, fn string, args []string, orgs []string) rec {
	r := rec{fn: fn, start: time.Now()}
	opts := []client.ProposalOption{client.WithArguments(args...)}
	if orgs != nil {
		opts = append(opts, client.WithEndorsingOrganizations(orgs...))
	}
	p, err := c.NewProposal(fn, opts...)
	if err != nil {
		r.code = "PROPOSAL_ERR"
		return r
	}
	t0 := time.Now()
	tx, err := p.Endorse()
	r.endorse = ms(time.Since(t0))
	if err != nil {
		r.code = "ENDORSE_REJECTED"
		if os.Getenv("DEBUG") != "" {
			fmt.Fprintln(os.Stderr, err)
		}
		return r
	}
	t1 := time.Now()
	cm, err := tx.Submit()
	r.submit = ms(time.Since(t1))
	if err != nil {
		r.code = "SUBMIT_ERR"
		return r
	}
	st, err := cm.Status()
	r.commit = ms(time.Since(t0))
	if err != nil {
		r.code = "STATUS_ERR"
		return r
	}
	r.code = st.Code.String()
	r.ok = st.Successful
	return r
}

func ms(d time.Duration) float64 { return float64(d.Microseconds()) / 1000 }

func getTrust(c *client.Contract, node string) map[string]any {
	b, err := c.EvaluateTransaction("GetTrust", node)
	if err != nil {
		return nil
	}
	var m map[string]any
	_ = json.Unmarshal(b, &m)
	return m
}

func main() {
	mode := flag.String("mode", "bench", "bench|func")
	fn := flag.String("fn", "UpdateTrust", "UpdateTrust|RecordTask")
	rate := flag.Float64("rate", 20, "target tx/s")
	dur := flag.Int("dur", 30, "seconds")
	nodes := flag.Int("nodes", 10, "fog nodes")
	out := flag.String("out", "bench.csv", "csv")
	tag := flag.String("tag", "", "run tag")
	flag.Parse()

	gw1, c1 := connect(1)
	defer c1.Close()
	defer gw1.Close()
	ct1 := gw1.GetNetwork("fogchannel").GetContract("trust")

	if *mode == "func" {
		gw2, c2 := connect(2)
		defer c2.Close()
		defer gw2.Close()
		ct2 := gw2.GetNetwork("fogchannel").GetContract("trust")
		w := csv.NewWriter(os.Stdout)
		w.Write([]string{"test", "result_code", "committed", "trust_before", "trust_after", "epoch_before", "epoch_after", "excluded_after"})
		node := "fog7"
		base := getTrust(ct1, node)
		ep := int64(base["epoch"].(float64))
		do := func(name string, c *client.Contract, args []string, orgs []string) {
			b := getTrust(ct1, node)
			r := run(c, "UpdateTrust", args, orgs)
			time.Sleep(200 * time.Millisecond)
			a := getTrust(ct1, node)
			w.Write([]string{name, r.code, strconv.FormatBool(r.ok), fmt.Sprint(b["trust"]), fmt.Sprint(a["trust"]), fmt.Sprint(b["epoch"]), fmt.Sprint(a["epoch"]), fmt.Sprint(a["excluded"])})
			w.Flush()
		}
		ep++
		do("valid_update_low_evidence", ct1, []string{node, fmt.Sprint(ep), "0.1", "0.2", "0.1", "dgst1"}, nil)
		ep++
		do("valid_update_low_evidence_2", ct1, []string{node, fmt.Sprint(ep), "0.0", "0.1", "0.1", "dgst1b"}, nil)
		do("replayed_epoch", ct1, []string{node, fmt.Sprint(ep), "1", "1", "1", "dgst2"}, nil)
		do("unauthorized_org2_identity", ct2, []string{node, fmt.Sprint(ep + 1), "1", "1", "1", "dgst3"}, nil)
		do("evidence_out_of_range", ct1, []string{node, fmt.Sprint(ep + 1), "1.5", "1", "1", "dgst4"}, nil)
		do("endorsed_by_org1_only_policy_violation", ct1, []string{node, fmt.Sprint(ep + 1), "1", "1", "1", "dgst5"}, []string{"Org1MSP"})
		// MVCC: two updates endorsed against the same state, submitted together
		b := getTrust(ct1, node)
		pA, _ := ct1.NewProposal("UpdateTrust", client.WithArguments(node, fmt.Sprint(ep+1), "1", "1", "1", "dA"))
		pB, _ := ct1.NewProposal("UpdateTrust", client.WithArguments(node, fmt.Sprint(ep+2), "1", "1", "1", "dB"))
		tA, _ := pA.Endorse()
		tB, _ := pB.Endorse()
		cA, _ := tA.Submit()
		cB, _ := tB.Submit()
		sA, _ := cA.Status()
		sB, _ := cB.Status()
		a := getTrust(ct1, node)
		w.Write([]string{"concurrent_A", sA.Code.String(), strconv.FormatBool(sA.Successful), fmt.Sprint(b["trust"]), fmt.Sprint(a["trust"]), fmt.Sprint(b["epoch"]), fmt.Sprint(a["epoch"]), fmt.Sprint(a["excluded"])})
		w.Write([]string{"concurrent_B_same_read_version", sB.Code.String(), strconv.FormatBool(sB.Successful), fmt.Sprint(b["trust"]), fmt.Sprint(a["trust"]), fmt.Sprint(b["epoch"]), fmt.Sprint(a["epoch"]), fmt.Sprint(a["excluded"])})
		// reinstatement: raise trust back above Tmin with good evidence
		e2 := int64(a["epoch"].(float64))
		for k := 1; k <= 3; k++ {
			do(fmt.Sprintf("good_evidence_%d", k), ct1, []string{node, fmt.Sprint(e2 + int64(k)), "1", "1", "1", "g"}, nil)
		}
		w.Flush()
		_ = ep
		return
	}

	closed := os.Getenv("CLOSED") != ""
	if closed && *fn == "UpdateTrust" {
		f, _ := os.Create(*out)
		w := csv.NewWriter(f)
		w.Write([]string{"tag", "fn", "t_start_ms", "endorse_ms", "submit_ms", "commit_ms", "code", "ok"})
		var mu sync.Mutex
		var wg sync.WaitGroup
		t00 := time.Now()
		deadline := t00.Add(time.Duration(*dur) * time.Second)
		for i := 0; i < *nodes; i++ {
			wg.Add(1)
			go func(i int) {
				defer wg.Done()
				node := fmt.Sprintf("fog%d", i+1)
				e := int64(getTrust(ct1, node)["epoch"].(float64))
				for time.Now().Before(deadline) {
					e++
					r := run(ct1, "UpdateTrust", []string{node, fmt.Sprint(e), "0.9", "1", "0.8", "d"}, nil)
					mu.Lock()
					w.Write([]string{*tag, "UpdateTrust", fmt.Sprintf("%.1f", ms(r.start.Sub(t00))), fmt.Sprintf("%.3f", r.endorse), fmt.Sprintf("%.3f", r.submit), fmt.Sprintf("%.3f", r.commit), r.code, strconv.FormatBool(r.ok)})
					mu.Unlock()
				}
			}(i)
		}
		wg.Wait()
		w.Flush()
		f.Close()
		return
	}
	// bench mode: open-loop arrivals at the target rate
	f, _ := os.Create(*out)
	w := csv.NewWriter(f)
	w.Write([]string{"tag", "fn", "t_start_ms", "endorse_ms", "submit_ms", "commit_ms", "code", "ok"})
	var mu sync.Mutex
	var wg sync.WaitGroup
	var seq int64
	epochs := make([]int64, *nodes)
	for i := range epochs {
		if m := getTrust(ct1, fmt.Sprintf("fog%d", i+1)); m != nil {
			epochs[i] = int64(m["epoch"].(float64))
		}
	}
	var emu sync.Mutex
	t00 := time.Now()
	interval := time.Duration(float64(time.Second) / *rate)
	tick := time.NewTicker(interval)
	end := time.After(time.Duration(*dur) * time.Second)
loop:
	for {
		select {
		case <-end:
			break loop
		case <-tick.C:
			k := atomic.AddInt64(&seq, 1)
			wg.Add(1)
			go func(k int64) {
				defer wg.Done()
				var args []string
				if *fn == "UpdateTrust" {
					i := int(k) % *nodes
					emu.Lock()
					epochs[i]++
					e := epochs[i]
					emu.Unlock()
					args = []string{fmt.Sprintf("fog%d", i+1), fmt.Sprint(e), "0.9", "1", "0.8", "d"}
				} else {
					args = []string{fmt.Sprintf("%s-task-%d", *tag, k), fmt.Sprintf("fog%d", int(k)%*nodes+1), "digest", "done", fmt.Sprint(time.Now().UnixMilli())}
				}
				r := run(ct1, *fn, args, nil)
				mu.Lock()
				w.Write([]string{*tag, *fn, fmt.Sprintf("%.1f", ms(r.start.Sub(t00))), fmt.Sprintf("%.3f", r.endorse), fmt.Sprintf("%.3f", r.submit), fmt.Sprintf("%.3f", r.commit), r.code, strconv.FormatBool(r.ok)})
				mu.Unlock()
			}(k)
		}
	}
	tick.Stop()
	wg.Wait()
	w.Flush()
	f.Close()
	fmt.Printf("done %d tx in %.1fs\n", seq, time.Since(t00).Seconds())
}
