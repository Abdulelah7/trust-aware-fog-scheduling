package main

import (
	"encoding/json"
	"fmt"
	"strconv"
	"time"

	"github.com/hyperledger/fabric-contract-api-go/v2/contractapi"
)

const (
	nodePrefix  = "FOGNODE_"
	eventPrefix = "EVENT_"
)

type TrustContract struct {
	contractapi.Contract
}

type FogNode struct {
	DocType      string  `json:"docType"`
	NodeID       string  `json:"nodeId"`
	Trust        float64 `json:"trust"`
	TrustVersion uint64  `json:"trustVersion"`
	UpdatedAt    string  `json:"updatedAt"`
	LastTxID     string  `json:"lastTxId"`
}

type ApplicationEvent struct {
	DocType      string `json:"docType"`
	EventID      string `json:"eventId"`
	NodeID       string `json:"nodeId"`
	EventType    string `json:"eventType"`
	EvidenceRef  string `json:"evidenceRef"`
	DigestSHA512 string `json:"digestSha512"`
	Outcome      string `json:"outcome"`
	CreatedAt    string `json:"createdAt"`
	TxID         string `json:"txId"`
}

type TrustUpdate struct {
	DocType     string  `json:"docType"`
	UpdateID    string  `json:"updateId"`
	NodeID      string  `json:"nodeId"`
	Previous    float64 `json:"previousTrust"`
	NewTrust    float64 `json:"newTrust"`
	R           float64 `json:"R"`
	V           float64 `json:"V"`
	F           float64 `json:"F"`
	Alpha       float64 `json:"alpha"`
	Beta1       float64 `json:"beta1"`
	Beta2       float64 `json:"beta2"`
	Beta3       float64 `json:"beta3"`
	CommittedAt string  `json:"committedAt"`
	TxID        string  `json:"txId"`
}

func nodeKey(id string) string  { return nodePrefix + id }
func eventKey(id string) string { return eventPrefix + id }

func (c *TrustContract) requireRole(ctx contractapi.TransactionContextInterface, role string) error {
	value, found, err := ctx.GetClientIdentity().GetAttributeValue("app.role")
	if err != nil {
		return fmt.Errorf("read client role: %w", err)
	}
	if !found || value != role {
		return fmt.Errorf("access denied: required app.role=%s", role)
	}
	return nil
}

// txTime returns the transaction's client timestamp, which is identical on
// every endorsing peer (time.Now() differs between peers and breaks endorsement).
func txTime(ctx contractapi.TransactionContextInterface) string {
	ts, err := ctx.GetStub().GetTxTimestamp()
	if err != nil || ts == nil {
		return ""
	}
	return time.Unix(ts.Seconds, int64(ts.Nanos)).UTC().Format(time.RFC3339Nano)
}

const paramsKey = "TRUSTPARAMS"

// TrustParams are fixed on-chain by an admin so a monitor cannot change alpha
// and beta from one update to the next.
type TrustParams struct {
	Alpha float64 `json:"alpha"`
	Beta1 float64 `json:"beta1"`
	Beta2 float64 `json:"beta2"`
	Beta3 float64 `json:"beta3"`
}

// SetTrustParams stores alpha and beta1..beta3 (admin only).
func (c *TrustContract) SetTrustParams(ctx contractapi.TransactionContextInterface, alphaText, beta1Text, beta2Text, beta3Text string) error {
	if err := c.requireRole(ctx, "admin"); err != nil {
		return err
	}
	var v [4]float64
	for i, t := range []string{alphaText, beta1Text, beta2Text, beta3Text} {
		x, err := strconv.ParseFloat(t, 64)
		if err != nil || x < 0 || x > 1 {
			return fmt.Errorf("parameter %d must be in [0,1]", i)
		}
		v[i] = x
	}
	if d := v[1] + v[2] + v[3] - 1.0; d > 1e-9 || d < -1e-9 {
		return fmt.Errorf("beta1 + beta2 + beta3 must equal 1")
	}
	b, _ := json.Marshal(TrustParams{v[0], v[1], v[2], v[3]})
	return ctx.GetStub().PutState(paramsKey, b)
}

func validID(s string) bool {
	if s == "" || len(s) > 128 {
		return false
	}
	for _, r := range s {
		if !(r >= 'a' && r <= 'z') && !(r >= 'A' && r <= 'Z') &&
			!(r >= '0' && r <= '9') && r != '-' && r != '_' && r != '.' {
			return false
		}
	}
	return true
}

func (c *TrustContract) RegisterNode(ctx contractapi.TransactionContextInterface, nodeID string, initialTrustText string) error {
	if err := c.requireRole(ctx, "admin"); err != nil {
		return err
	}
	if !validID(nodeID) {
		return fmt.Errorf("invalid node id")
	}
	trust, err := strconv.ParseFloat(initialTrustText, 64)
	if err != nil || trust < 0 || trust > 1 {
		return fmt.Errorf("initial trust must be in [0,1]")
	}
	key := nodeKey(nodeID)
	exists, err := ctx.GetStub().GetState(key)
	if err != nil {
		return fmt.Errorf("read node: %w", err)
	}
	if exists != nil {
		return fmt.Errorf("node %s already exists", nodeID)
	}
	node := FogNode{
		DocType: "fogNode", NodeID: nodeID, Trust: trust, TrustVersion: 0,
		UpdatedAt: txTime(ctx), LastTxID: ctx.GetStub().GetTxID(),
	}
	b, err := json.Marshal(node)
	if err != nil {
		return err
	}
	return ctx.GetStub().PutState(key, b)
}

func (c *TrustContract) RecordApplicationEvent(
	ctx contractapi.TransactionContextInterface,
	eventID, nodeID, eventType, evidenceRef, digestSHA512, outcome string,
) error {
	if err := c.requireRole(ctx, "monitor"); err != nil {
		return err
	}
	if !validID(eventID) || !validID(nodeID) {
		return fmt.Errorf("invalid event or node id")
	}
	if eventType != "TASK_RESULT" && eventType != "FAULT" && eventType != "SCHEDULING" {
		return fmt.Errorf("unsupported event type")
	}
	if outcome != "SUCCESS" && outcome != "FAILURE" && outcome != "OBSERVED" {
		return fmt.Errorf("unsupported outcome")
	}
	if len(digestSHA512) != 128 {
		return fmt.Errorf("SHA-512 digest must be 128 hexadecimal characters")
	}
	if _, err := strconv.ParseUint(digestSHA512, 16, 64); err != nil {
		// Validate every character; ParseUint above is not suitable for 512-bit values.
		for _, ch := range digestSHA512 {
			if !((ch >= '0' && ch <= '9') || (ch >= 'a' && ch <= 'f') || (ch >= 'A' && ch <= 'F')) {
				return fmt.Errorf("digest must be hexadecimal")
			}
		}
	}
	if evidenceRef == "" || len(evidenceRef) > 512 {
		return fmt.Errorf("evidence reference required")
	}
	if _, err := ctx.GetStub().GetState(nodeKey(nodeID)); err != nil {
		return err
	} else if state, _ := ctx.GetStub().GetState(nodeKey(nodeID)); state == nil {
		return fmt.Errorf("unknown fog node")
	}
	key := eventKey(eventID)
	old, err := ctx.GetStub().GetState(key)
	if err != nil {
		return err
	}
	if old != nil {
		return fmt.Errorf("event id already exists")
	}
	e := ApplicationEvent{
		DocType: "applicationEvent", EventID: eventID, NodeID: nodeID, EventType: eventType,
		EvidenceRef: evidenceRef, DigestSHA512: digestSHA512, Outcome: outcome,
		CreatedAt: txTime(ctx), TxID: ctx.GetStub().GetTxID(),
	}
	b, err := json.Marshal(e)
	if err != nil {
		return err
	}
	return ctx.GetStub().PutState(key, b)
}

func (c *TrustContract) UpdateTrust(
	ctx contractapi.TransactionContextInterface,
	updateID, nodeID, expectedVersionText, rText, vText, fText string,
) error {
	if err := c.requireRole(ctx, "monitor"); err != nil {
		return err
	}
	if !validID(updateID) || !validID(nodeID) {
		return fmt.Errorf("invalid update or node id")
	}
	if old, err := ctx.GetStub().GetState("TRUSTUPDATE_" + updateID); err != nil {
		return err
	} else if old != nil {
		return fmt.Errorf("update id already used (replay)")
	}
	expectedVersion, err := strconv.ParseUint(expectedVersionText, 10, 64)
	if err != nil {
		return fmt.Errorf("expected version must be a non-negative integer")
	}
	parse := func(label, value string) (float64, error) {
		x, err := strconv.ParseFloat(value, 64)
		if err != nil || x < 0 || x > 1 {
			return 0, fmt.Errorf("%s must be in [0,1]", label)
		}
		return x, nil
	}
	R, err := parse("R", rText)
	if err != nil {
		return err
	}
	V, err := parse("V", vText)
	if err != nil {
		return err
	}
	F, err := parse("F", fText)
	if err != nil {
		return err
	}
	pb, err := ctx.GetStub().GetState(paramsKey)
	if err != nil {
		return err
	}
	if pb == nil {
		return fmt.Errorf("trust parameters not set")
	}
	var tp TrustParams
	if err = json.Unmarshal(pb, &tp); err != nil {
		return err
	}
	alpha, b1, b2, b3 := tp.Alpha, tp.Beta1, tp.Beta2, tp.Beta3
	key := nodeKey(nodeID)
	raw, err := ctx.GetStub().GetState(key)
	if err != nil {
		return err
	}
	if raw == nil {
		return fmt.Errorf("unknown fog node")
	}
	var node FogNode
	if err = json.Unmarshal(raw, &node); err != nil {
		return err
	}
	if node.TrustVersion != expectedVersion {
		return fmt.Errorf("stale evidence: node trust version is %d, update expects %d", node.TrustVersion, expectedVersion)
	}
	next := alpha*node.Trust + (1-alpha)*(b1*R+b2*V+b3*F)
	if next < 0 || next > 1 {
		return fmt.Errorf("calculated trust outside [0,1]")
	}

	record := TrustUpdate{
		DocType: "trustUpdate", UpdateID: updateID, NodeID: nodeID, Previous: node.Trust, NewTrust: next,
		R: R, V: V, F: F, Alpha: alpha, Beta1: b1, Beta2: b2, Beta3: b3,
		CommittedAt: txTime(ctx), TxID: ctx.GetStub().GetTxID(),
	}
	b, err := json.Marshal(record)
	if err != nil {
		return err
	}
	if err = ctx.GetStub().PutState("TRUSTUPDATE_"+updateID, b); err != nil {
		return err
	}
	node.Trust = next
	node.TrustVersion++
	node.UpdatedAt = record.CommittedAt
	node.LastTxID = ctx.GetStub().GetTxID()
	nb, err := json.Marshal(node)
	if err != nil {
		return err
	}
	return ctx.GetStub().PutState(key, nb)
}

func (c *TrustContract) ReadNode(ctx contractapi.TransactionContextInterface, nodeID string) (*FogNode, error) {
	raw, err := ctx.GetStub().GetState(nodeKey(nodeID))
	if err != nil {
		return nil, err
	}
	if raw == nil {
		return nil, fmt.Errorf("node %s not found", nodeID)
	}
	var node FogNode
	if err = json.Unmarshal(raw, &node); err != nil {
		return nil, err
	}
	return &node, nil
}

func (c *TrustContract) ReadApplicationEvent(ctx contractapi.TransactionContextInterface, eventID string) (*ApplicationEvent, error) {
	raw, err := ctx.GetStub().GetState(eventKey(eventID))
	if err != nil {
		return nil, err
	}
	if raw == nil {
		return nil, fmt.Errorf("event %s not found", eventID)
	}
	var event ApplicationEvent
	if err = json.Unmarshal(raw, &event); err != nil {
		return nil, err
	}
	return &event, nil
}

func (c *TrustContract) ReadTrustUpdate(ctx contractapi.TransactionContextInterface, updateID string) (*TrustUpdate, error) {
	raw, err := ctx.GetStub().GetState("TRUSTUPDATE_" + updateID)
	if err != nil {
		return nil, err
	}
	if raw == nil {
		return nil, fmt.Errorf("trust update %s not found", updateID)
	}
	var update TrustUpdate
	if err = json.Unmarshal(raw, &update); err != nil {
		return nil, err
	}
	return &update, nil
}

func (c *TrustContract) GetNodeHistory(ctx contractapi.TransactionContextInterface, nodeID string) (string, error) {
	iter, err := ctx.GetStub().GetHistoryForKey(nodeKey(nodeID))
	if err != nil {
		return "", err
	}
	defer iter.Close()
	type historyItem struct {
		TxID      string          `json:"txId"`
		Timestamp string          `json:"timestamp"`
		IsDelete  bool            `json:"isDelete"`
		Value     json.RawMessage `json:"value"`
	}
	items := []historyItem{}
	for iter.HasNext() {
		mod, err := iter.Next()
		if err != nil {
			return "", err
		}
		ts := time.Unix(mod.Timestamp.Seconds, int64(mod.Timestamp.Nanos)).UTC().Format(time.RFC3339Nano)
		items = append(items, historyItem{TxID: mod.TxId, Timestamp: ts, IsDelete: mod.IsDelete, Value: json.RawMessage(mod.Value)})
	}
	b, err := json.Marshal(items)
	return string(b), err
}

func main() {
	cc, err := contractapi.NewChaincode(&TrustContract{})
	if err != nil {
		panic(err)
	}
	if err = cc.Start(); err != nil {
		panic(err)
	}
}
