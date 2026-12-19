# ---------- stage 1: build the Go web player (Telegram Mini App + synced player) ----------
FROM golang:1.27 AS webbuilder

WORKDIR /src
COPY webplayer/go.mod webplayer/go.sum ./
RUN go mod download
COPY webplayer/ .
RUN go generate
RUN CGO_ENABLED=0 GOOS=linux go build -o tgweb main.go

# ---------- stage 2: the music bot (+ web player binary) ----------
FROM nikolaik/python-nodejs:python3.10-nodejs20

RUN curl -L https://johnvansickle.com/ffmpeg/releases/ffmpeg-release-amd64-static.tar.xz \
    -o ffmpeg.tar.xz && \
    tar -xJf ffmpeg.tar.xz && \
    mv ffmpeg-*-static/ffmpeg /usr/local/bin/ && \
    mv ffmpeg-*-static/ffprobe /usr/local/bin/ && \
    rm -rf ffmpeg*

# deno is used by yt-dlp for YouTube JS challenges (needed by the web player downloader)
RUN curl -fsSL https://deno.land/install.sh | sh \
    && ln -sf /root/.deno/bin/deno /usr/local/bin/deno
ENV DENO_INSTALL="/root/.deno"
ENV PATH="${DENO_INSTALL}/bin:${PATH}"

COPY --from=webbuilder /src/tgweb /usr/local/bin/tgweb
COPY --from=webbuilder /src/libtdjson.so* /usr/local/lib/
RUN ldconfig
ENV LD_LIBRARY_PATH="/usr/local/lib:${LD_LIBRARY_PATH}"

COPY . /app/
WORKDIR /app/

# the web player loads ./libtdjson.so from its working directory (/app)
RUN set -e; \
    lib="$(ls /usr/local/lib/libtdjson.so* | head -n1)"; \
    cp "$lib" /app/libtdjson.so

RUN pip3 install --no-cache-dir -r requirements.txt

# the web player calls the `yt-dlp` command: use the nightly binary (YouTube changes constantly)
RUN curl -fsSL https://github.com/yt-dlp/yt-dlp-nightly-builds/releases/latest/download/yt-dlp_linux \
    -o /usr/local/bin/yt-dlp && chmod +x /usr/local/bin/yt-dlp

CMD ["bash", "start"]
