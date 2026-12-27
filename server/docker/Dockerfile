# Build from an unpacked server package, whose folder this file is in:
#     docker build --target slim -t bloodcraft-server:slim .     runs plugins that are already built
#     docker build -t bloodcraft-server .                        also compiles plugins, about 800 MB more
#
# The full image needs the Blood toolchain beside it as toolchain/ (tools/package-server --toolchain).

FROM debian:13-slim AS slim
# Players' data and settings live in /data and nowhere else.
RUN groupadd -g 10001 bloodcraft && useradd -u 10001 -g 10001 -d /data -s /usr/sbin/nologin bloodcraft \
 && mkdir /data && chown 10001:10001 /data
COPY bloodcraft-server bcraft tailcat* LICENSE THIRD_PARTY.md /opt/bloodcraft/
COPY kit /opt/bloodcraft/kit
COPY docs /opt/bloodcraft/docs
ENV BLOODCRAFT_HOME=/data BLOODCRAFT_SOCKET=/data/server.sock HOME=/data PATH=/opt/bloodcraft:/usr/bin:/bin
USER 10001:10001
WORKDIR /data
VOLUME /data
EXPOSE 25077
STOPSIGNAL SIGTERM
HEALTHCHECK --interval=30s --timeout=6s --start-period=30s CMD ["bloodcraft-server", "--health"]
ENTRYPOINT ["bloodcraft-server"]

FROM slim AS full
USER root
# The smallest compiler that builds plugins: clang, a linker and the C library's files, without the C++
# headers, sanitizers and libraries that come along.
RUN printf 'path-exclude=%s\n' '/usr/include/c++/*' '/usr/include/x86_64-linux-gnu/c++/*' '/usr/lib/x86_64-linux-gnu/libclang-19.so*' \
      '/usr/lib/gcc/*/libstdc++*' '/usr/lib/gcc/*/lib?san*' '/usr/lib/gcc/*/libhwasan*' '/usr/lib/gcc/*/libgfortran*' '/usr/lib/gcc/*/libobjc*' \
      '/usr/lib/gcc/*/cc1*' '/usr/share/doc/*' '/usr/share/man/*' '/usr/share/locale/*' > /etc/dpkg/dpkg.cfg.d/small \
 && apt-get update && apt-get install -y --no-install-recommends clang-19 libc6-dev \
 && ln -s clang-19 /usr/bin/clang && rm -rf /var/lib/apt/lists/* /var/cache/apt/* /var/log/*
COPY toolchain /opt/blood
ENV PATH=/opt/bloodcraft:/opt/blood:/usr/bin:/bin
USER 10001:10001
