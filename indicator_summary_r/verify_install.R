#!/usr/bin/env Rscript

# Simple verification script to test if the package was installed correctly

cat("Testing indicatorsummary package installation...\n\n")

# Test 1: Can we load the package?
cat("Test 1: Loading package... ")
success <- tryCatch({
  library(indicatorsummary)
  TRUE
}, error = function(e) {
  cat("FAILED\n")
  cat("Error:", conditionMessage(e), "\n")
  FALSE
})

if (!success) {
  cat("\nPackage is not installed. Please run install.R first.\n")
  quit(save = "no", status = 1)
}
cat("OK\n")

# Test 2: Check that main functions are available
cat("Test 2: Checking exported functions... ")
expected_functions <- c(
  "calculate_indicator_summary",
  "read_raster_window",
  "generate_latitude_weights",
  "latitude_rescaler",
  "double_weighted_geometric_mean_3d"
)

all_found <- TRUE
for (func in expected_functions) {
  if (!exists(func, mode = "function")) {
    cat("\nMissing function:", func, "\n")
    all_found <- FALSE
  }
}

if (!all_found) {
  cat("FAILED\n")
  quit(save = "no", status = 1)
}
cat("OK\n")

# Test 3: Check dependencies
cat("Test 3: Checking dependencies... ")
deps_ok <- TRUE
if (!requireNamespace("terra", quietly = TRUE)) {
  cat("\nMissing dependency: terra\n")
  deps_ok <- FALSE
}
if (!requireNamespace("sf", quietly = TRUE)) {
  cat("\nMissing dependency: sf\n")
  deps_ok <- FALSE
}

if (!deps_ok) {
  cat("FAILED\n")
  quit(save = "no", status = 1)
}
cat("OK\n")

# Test 4: Test help pages
cat("Test 4: Checking documentation... ")
help_available <- tryCatch({
  help_text <- utils::capture.output(help(calculate_indicator_summary))
  length(help_text) > 0
}, error = function(e) {
  FALSE
})

if (!help_available) {
  cat("WARNING - Help pages may not be available\n")
} else {
  cat("OK\n")
}

cat("\n✓ All tests passed!\n\n")
cat("The indicatorsummary package is ready to use.\n")
cat("Try running:\n")
cat("  library(indicatorsummary)\n")
cat("  ?calculate_indicator_summary\n\n")
