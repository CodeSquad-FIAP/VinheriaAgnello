FROM alpine:3.20
RUN apk add --no-cache iproute2 busybox
COPY udhcpc-hook.sh /scripts/udhcpc-hook.sh
COPY lease.sh /scripts/lease.sh
RUN sed -i 's/\r$//' /scripts/*.sh && chmod +x /scripts/*.sh
CMD ["sleep", "infinity"]
