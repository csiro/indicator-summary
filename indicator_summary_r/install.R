#!/usr/bin/env Rscript

# Installation script for indicatorsummary R package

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

# Get the directory of this script
script_dir <- dirname(sys.frame(1)$ofile)
if (is.null(script_dir) || script_dir == "") {
  script_dir <- getwd()
}

# Install the package
install.packages(script_dir, repos = NULL, type = "source")

cat("\n✓ Installation complete!\n\n")
cat("To use the package, run:\n")
cat("  library(indicatorsummary)\n")
cat("  ?calculate_indicator_summary\n\n")
