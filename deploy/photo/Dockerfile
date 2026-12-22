# This context is an allowlist assembled by scripts/build-photo-image.sh.
FROM cgr.dev/chainguard/glibc-dynamic@sha256:8d154854285799e1f29d173513103a977f92d5445dd67477cda6d81c63f6042d
LABEL org.opencontainers.image.title="Tintype Photo API" \
      org.opencontainers.image.description="Local image detection with bundled noncommercial v0.6.0 weights" \
      org.opencontainers.image.source="https://github.com/cheesejaguar/tintype" \
      org.opencontainers.image.documentation="https://github.com/cheesejaguar/tintype/tree/main/deploy/photo" \
      org.opencontainers.image.licenses="(MIT OR Apache-2.0) AND CC-BY-NC-SA-4.0"
COPY --chmod=0444 models/tintype.json models/tintype.safetensors models/commfor-384.safetensors models/LICENSE.md /models/
COPY --chmod=0444 LICENSE-MIT LICENSE-APACHE NOTICE.md /usr/share/doc/tintype/
COPY --chmod=0555 tintype-photo /tintype-photo
USER 65532:65532
ENV RAYON_NUM_THREADS=2 TINTYPE_DIRECT_WEIGHTS=1 TINTYPE_PARALLEL_LOAD=1
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=4s --start-period=10s --retries=3 CMD ["/tintype-photo", "healthcheck"]
ENTRYPOINT ["/tintype-photo"]
CMD ["serve", "--photos-only", "--bind", "0.0.0.0:8080", "--device", "cpu"]
