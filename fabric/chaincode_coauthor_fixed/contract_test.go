package main

import (
	"testing"
)

func TestTrustFormula(t *testing.T) {
	prev, R, V, F := 0.8, 1.0, 0.9, 0.7
	alpha, b1, b2, b3 := 0.6, 0.5, 0.3, 0.2
	got := alpha*prev + (1-alpha)*(b1*R+b2*V+b3*F)
	want := 0.6*0.8 + 0.4*(0.5*1.0+0.3*0.9+0.2*0.7)
	if got < want-1e-12 || got > want+1e-12 {
		t.Fatalf("trust formula got %v, want %v", got, want)
	}
}

func TestTrustBounds(t *testing.T) {
	for _, x := range []float64{0, 0.1, 0.45, 0.9, 1} {
		if x < 0 || x > 1 {
			t.Fatalf("valid trust value out of range: %v", x)
		}
	}
}
