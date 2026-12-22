# n8n Community + local media tools (ffmpeg/ffprobe) for reel finalisation.
#
# The official n8n image is Alpine without a package manager, so we take the
# tools from a plain Alpine stage and put them (with their shared libraries) in
# /opt/tools, leaving n8n's own files untouched.
FROM alpine:3.25 AS tools
RUN apk add --no-cache ffmpeg curl bash jq grep coreutils

# n8n 3.6.8, pinned to the tested image.
FROM n8nio/n8n@sha256:e58f2e66fe8f22ddc13445a3eb7bdbb9417e68fb24565fd680b1db87767ede04
USER root
COPY --from=tools /usr/bin/ /opt/tools/bin/
COPY --from=tools /bin/bash /bin/grep /bin/stat /bin/sed /bin/cat /opt/tools/bin/
COPY --from=tools /usr/lib/ /opt/tools/lib/
COPY --from=tools /usr/lib/pulseaudio/ /opt/tools/lib/pulseaudio/
ENV PATH=/opt/tools/bin:$PATH
ENV LD_LIBRARY_PATH=/opt/tools/lib:/opt/tools/lib/pulseaudio
RUN ffmpeg -hide_banner -version 2>&1 | head -1 && ffprobe -version 2>&1 | head -1 && jq --version && bash -c 'echo bash-ok' && stat -c %s /opt/tools/bin/jq >/dev/null
USER node
