# This context is an allowlist assembled by scripts/build-photo-image.sh.
FROM gcr.io/distroless/cc-debian13:nonroot@sha256:147226966a55b5d45e282d5c504872f2b0abcc2ef2a3a7eba44f8e175f872bdd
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
