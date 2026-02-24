#!/usr/bin/env Rscript

# Installation script for indicatorsummary R package

find_package_dir <- function() {
  cmd_args <- commandArgs(trailingOnly = FALSE)
  file_arg_idx <- grep("^--file=", cmd_args)
  script_path <- NULL
  if (length(file_arg_idx) > 0) {
    script_path <- sub("^--file=", "", cmd_args[file_arg_idx[1]])
  }

  candidates <- unique(c(
    if (!is.null(script_path)) dirname(normalizePath(script_path, mustWork = FALSE)) else NULL,
    normalizePath(getwd(), mustWork = FALSE),
    normalizePath(file.path(getwd(), "indicator_summary_r"), mustWork = FALSE)
  ))

  for (candidate in candidates) {
    if (!is.na(candidate) && nzchar(candidate) && file.exists(file.path(candidate, "DESCRIPTION"))) {
      return(candidate)
    }
  }

  stop(
    "Could not find package directory containing DESCRIPTION. ",
    "Run this script from the package folder or repo root."
  )
}

cat("Installing indicatorsummary R package...\n\n")

# Check for required packages
required_packages <- c("terra", "sf", "methods")

cat("Checking dependencies...\n")
for (pkg in required_packages) {
  if (!requireNamespace(pkg, quietly = TRUE)) {
    cat(sprintf("Installing %s...\n", pkg))
    install.packages(pkg, repos = "https://cloud.r-project.org/")
  } else {
    cat(sprintf("  %s: already installed\n", pkg))
  }
}

cat("\nInstalling indicatorsummary package...\n")

# Resolve package directory robustly across Rscript / source() / RStudio
package_dir <- find_package_dir()
cat(sprintf("Using package directory: %s\n", package_dir))

# Install the package
install.packages(package_dir, repos = NULL, type = "source")

cat("\n✓ Installation complete!\n\n")
cat("To use the package, run:\n")
cat("  library(indicatorsummary)\n")
cat("  ?calculate_indicator_summary\n\n")
