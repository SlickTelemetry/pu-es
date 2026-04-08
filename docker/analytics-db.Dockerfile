FROM postgres:17

# Install required packages
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
    postgresql-17-cron \
    && rm -rf /var/lib/apt/lists/*

# Add pg_cron to shared_preload_libraries
RUN echo "shared_preload_libraries = 'pg_cron'" >> /var/lib/postgresql/data/postgresql.conf
