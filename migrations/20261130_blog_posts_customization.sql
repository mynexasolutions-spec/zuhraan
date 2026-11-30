-- Per-post options for the blog article page. Safe to run more than once.
-- Run after 20261130_blog_posts.sql and before restarting the application.
BEGIN;

ALTER TABLE public.blog_post ADD COLUMN IF NOT EXISTS highlight_word VARCHAR(60);
ALTER TABLE public.blog_post ADD COLUMN IF NOT EXISTS takeaway VARCHAR(600);
ALTER TABLE public.blog_post ADD COLUMN IF NOT EXISTS related_ids VARCHAR(100);

COMMIT;
