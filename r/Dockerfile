FROM rocker/r-ver:4.4.3@sha256:3dae5d2eeddf74f10e0a81fb6b7ae350295e288000304f438b844b2c1e00fe2c

# Binary CRAN snapshot pinned to 2025-04-10 (jsonlite 2.0.0, rugarch 1.5-3)
RUN Rscript -e ' \
  options(repos = c(CRAN = "https://p3m.dev/cran/__linux__/noble/2025-04-10")); \
  install.packages(c("jsonlite", "rugarch"), Ncpus = 2); \
  stopifnot( \
    as.character(packageVersion("jsonlite")) == "2.0.0", \
    as.character(packageVersion("rugarch")) == "1.5.3" \
  ); \
  suppressPackageStartupMessages({ library(jsonlite); library(rugarch) }) \
' && rm -rf /tmp/Rtmp*

WORKDIR /work
