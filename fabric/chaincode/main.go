// Trust-management chaincode for the blockchain-integrated fog framework.
// Implements the revised Algorithm 2: trust updates arrive as separate,
// authorized transactions submitted by the monitoring service after it has
// observed committed task outcomes. A failed (invalid) update transaction
// changes nothing, because Fabric discards its write set at validation.
//
// Runs as chaincode-as-a-service (CCAAS).
package main

import (
	"encoding/json"
	"fmt"
	"os"
	"strconv"

	"github.com/hyperledger/fabric-chaincode-go/v2/pkg/cid"
	"github.com/hyperledger/fabric-chaincode-go/v2/shim"
	pb "github.com/hyperledger/fabric-protos-go-apiv2/peer"
)

type TrustRecord struct {
	Node     string  `json:"node"`
	Trust    float64 `json:"trust"`
	Epoch    int64   `json:"epoch"`
	Excluded bool    `json:"excluded"`
	Evidence string  `json:"evidence"` // SHA-512 digest of off-chain evidence
}

type TaskRecord struct {
	Task   string `json:"task"`
	Node   string `json:"node"`
	Digest string `json:"digest"`
	Status string `json:"status"`
	TS     int64  `json:"ts"`
}

type Params struct {
	Alpha float64 `json:"alpha"`
	B1    float64 `json:"b1"`
	B2    float64 `json:"b2"`
	B3    float64 `json:"b3"`
	Tmin  float64 `json:"tmin"`
	Init  float64 `json:"init"`
	// MSP allowed to submit trust updates (the monitoring service's org)
	MonitorMSP string `json:"monitor_msp"`
}

type TrustCC struct{}

func (t *TrustCC) Init(stub shim.ChaincodeStubInterface) *pb.Response {
	return shim.Success(nil)
}

func getParams(stub shim.ChaincodeStubInterface) (*Params, error) {
	b, err := stub.GetState("PARAMS")
	if err != nil || b == nil {
		return nil, fmt.Errorf("params not set")
	}
	var p Params
	if err := json.Unmarshal(b, &p); err != nil {
		return nil, err
	}
	return &p, nil
}

func f(s string) (float64, error) { return strconv.ParseFloat(s, 64) }

func (t *TrustCC) Invoke(stub shim.ChaincodeStubInterface) *pb.Response {
	fn, args := stub.GetFunctionAndParameters()
	switch fn {
	case "SetParams": // args: json
		var p Params
		if err := json.Unmarshal([]byte(args[0]), &p); err != nil {
			return shim.Error(err.Error())
		}
		if s := p.B1 + p.B2 + p.B3; s < 0.999 || s > 1.001 {
			return shim.Error("beta weights must sum to 1")
		}
		b, _ := json.Marshal(p)
		if err := stub.PutState("PARAMS", b); err != nil {
			return shim.Error(err.Error())
		}
		return shim.Success(nil)

	case "RegisterNode": // args: node
		p, err := getParams(stub)
		if err != nil {
			return shim.Error(err.Error())
		}
		key := "TRUST_" + args[0]
		if old, _ := stub.GetState(key); old != nil {
			return shim.Error("node exists")
		}
		r := TrustRecord{Node: args[0], Trust: p.Init, Epoch: 0, Excluded: p.Init < p.Tmin}
		b, _ := json.Marshal(r)
		if err := stub.PutState(key, b); err != nil {
			return shim.Error(err.Error())
		}
		return shim.Success(b)

	case "UpdateTrust": // args: node, epoch, R, V, F, evidenceDigest
		if len(args) != 6 {
			return shim.Error("UpdateTrust needs 6 args")
		}
		p, err := getParams(stub)
		if err != nil {
			return shim.Error(err.Error())
		}
		msp, err := cid.GetMSPID(stub)
		if err != nil || msp != p.MonitorMSP {
			return shim.Error("caller not authorized to update trust")
		}
		key := "TRUST_" + args[0]
		b, err := stub.GetState(key)
		if err != nil || b == nil {
			return shim.Error("unknown node")
		}
		var r TrustRecord
		_ = json.Unmarshal(b, &r)
		epoch, err := strconv.ParseInt(args[1], 10, 64)
		if err != nil || epoch <= r.Epoch {
			// stale or replayed evidence: reject, committed trust unchanged
			return shim.Error("stale or replayed epoch")
		}
		R, e1 := f(args[2])
		V, e2 := f(args[3])
		F, e3 := f(args[4])
		if e1 != nil || e2 != nil || e3 != nil || R < 0 || R > 1 || V < 0 || V > 1 || F < 0 || F > 1 {
			return shim.Error("evidence values must lie in [0,1]")
		}
		r.Trust = p.Alpha*r.Trust + (1-p.Alpha)*(p.B1*R+p.B2*V+p.B3*F)
		r.Epoch = epoch
		r.Excluded = r.Trust < p.Tmin // low-trust and reinstatement both recorded
		r.Evidence = args[5]
		nb, _ := json.Marshal(r)
		if err := stub.PutState(key, nb); err != nil {
			return shim.Error(err.Error())
		}
		_ = stub.SetEvent("TrustUpdated", nb)
		return shim.Success(nb)

	case "RecordTask": // args: task, node, digest, status, ts
		if len(args) != 5 {
			return shim.Error("RecordTask needs 5 args")
		}
		ts, _ := strconv.ParseInt(args[4], 10, 64)
		r := TaskRecord{Task: args[0], Node: args[1], Digest: args[2], Status: args[3], TS: ts}
		key := "TASK_" + args[0]
		if old, _ := stub.GetState(key); old != nil {
			return shim.Error("duplicate task record") // replay protection at ledger level
		}
		b, _ := json.Marshal(r)
		if err := stub.PutState(key, b); err != nil {
			return shim.Error(err.Error())
		}
		return shim.Success(nil)

	case "GetTrust": // args: node
		b, err := stub.GetState("TRUST_" + args[0])
		if err != nil || b == nil {
			return shim.Error("unknown node")
		}
		return shim.Success(b)
	}
	return shim.Error("unknown function " + fn)
}

func main() {
	server := &shim.ChaincodeServer{
		CCID:    os.Getenv("CHAINCODE_ID"),
		Address: os.Getenv("CHAINCODE_SERVER_ADDRESS"),
		CC:      &TrustCC{},
		TLSProps: shim.TLSProperties{Disabled: true},
	}
	if err := server.Start(); err != nil {
		fmt.Println("error starting chaincode:", err)
		os.Exit(1)
	}
}
