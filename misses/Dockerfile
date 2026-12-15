# syntax=docker/dockerfile:1
FROM rust:bookworm AS build
WORKDIR /source
COPY Cargo.toml Cargo.lock ./
COPY src src
RUN cargo build --release --locked --bin tintype-misses

FROM debian:bookworm-slim
COPY --from=build /source/target/release/tintype-misses /usr/local/bin/tintype-misses
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/usr/local/bin/tintype-misses"]
