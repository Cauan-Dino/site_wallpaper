FROM clamav/clamav:stable

RUN { \
    echo "TCPSocket 3310"; \
    echo "TCPAddr 0.0.0.0"; \
    echo "LocalSocket /tmp/clamd.sock"; \
    echo "DatabaseDirectory /var/lib/clamav"; \
    echo "LogFile /var/log/clamav/clamd.log"; \
    } > /etc/clamav/clamd.conf