FROM agentiq-source:astropy-12907

USER root

COPY sanitize.sh /tmp/agentiq-sanitize.sh

RUN sed -i 's/\r$//' /tmp/agentiq-sanitize.sh \
    && /bin/bash /tmp/agentiq-sanitize.sh \
    && rm -f /tmp/agentiq-sanitize.sh

WORKDIR /testbed

USER 65534:65534