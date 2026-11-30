BEGIN;

CREATE TABLE IF NOT EXISTS public.blog_post (
    id SERIAL PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    slug VARCHAR(200) NOT NULL UNIQUE,
    excerpt VARCHAR(500),
    content TEXT NOT NULL DEFAULT '',
    category VARCHAR(60),
    author VARCHAR(100),
    cover_image VARCHAR(500),
    cover_image_pub_id VARCHAR(255),
    cover_image_alt VARCHAR(200),
    seo_title VARCHAR(200),
    seo_description VARCHAR(300),
    status VARCHAR(20) NOT NULL DEFAULT 'draft'
        CHECK (status IN ('draft', 'published')),
    published_at TIMESTAMP WITHOUT TIME ZONE,
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT (timezone('utc', now())),
    updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT (timezone('utc', now()))
);

CREATE INDEX IF NOT EXISTS ix_blog_post_status_published_at
    ON public.blog_post (status, published_at DESC);

-- Only the Flask server (direct database connection) reads and writes posts.
-- RLS with no policies blocks the public Supabase REST API.
ALTER TABLE public.blog_post ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.blog_post FROM anon, authenticated;
REVOKE ALL ON SEQUENCE public.blog_post_id_seq FROM anon, authenticated;

COMMIT;
