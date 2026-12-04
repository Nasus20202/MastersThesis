package model

func OutcomeRate(metrics Metrics) float64 {
	return Ratio(metrics.Full, metrics.Attempts)
}

func Ratio(passed, total int) float64 {
	if total == 0 {
		return 0
	}
	return float64(passed) / float64(total)
}

func CacheRatio(prompt, cached int) float64 {
	if prompt <= 0 {
		return 0
	}
	return float64(cached) / float64(prompt)
}

func TokensPerSecond(tokens int, seconds float64) float64 {
	if seconds <= 0 {
		return 0
	}
	return float64(tokens) / seconds
}

// AcceptanceRate is false when nothing was drafted.
func AcceptanceRate(accepted, drafted int) (float64, bool) {
	if drafted <= 0 {
		return 0, false
	}
	return float64(accepted) / float64(drafted), true
}

type number interface{ ~int | ~float64 }

func Sum[T number](values []T) T {
	var total T
	for _, value := range values {
		total += value
	}
	return total
}

func Mean[T number](values []T) float64 {
	if len(values) == 0 {
		return 0
	}
	return float64(Sum(values)) / float64(len(values))
}
