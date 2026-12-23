FROM golang:1.27-alpine AS builder

RUN apk add --no-cache git ca-certificates build-base

WORKDIR /build

COPY go.mod go.sum main.go example-config.yaml docker-run.sh ./
COPY internal/ ./internal/

RUN set -ex \
	&& cd /build \
	&& CGO_ENABLED=1 go build -tags goolm -o matrix-wechat

FROM alpine:latest

RUN apk add --no-cache --update --quiet --no-progress tzdata ffmpeg ca-certificates \
	&& cp /usr/share/zoneinfo/Asia/Shanghai /etc/localtime \
	&& echo "Asia/Shanghai" > /etc/timezone

COPY --from=builder /build/matrix-wechat /usr/bin/matrix-wechat
COPY --from=builder /build/example-config.yaml /opt/matrix-wechat/example-config.yaml
COPY --from=builder /build/docker-run.sh /docker-run.sh
# The exec bit (and safe LF line endings) can be lost when the build context
# comes from a Windows checkout: normalize before installing.
RUN sed -i 's/\r$//' /docker-run.sh && chmod +x /docker-run.sh

VOLUME /data
WORKDIR /data

CMD ["/docker-run.sh"]
