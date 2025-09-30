FROM postgres:15

# Install required packages
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
    postgresql-15-cron \
    && rm -rf /var/lib/apt/lists/*

# Add pg_cron to shared_preload_libraries
RUN echo "shared_preload_libraries = 'pg_cron'" >> /usr/share/postgresql/15/postgresql.conf.sample
