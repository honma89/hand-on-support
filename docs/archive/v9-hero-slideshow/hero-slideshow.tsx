"use client";

import { useEffect, useState } from "react";
import Image from "next/image";
import { cn } from "@/lib/utils";

interface HeroSlideshowProps {
  images: string[];
  intervalMs?: number;
}

/**
 * Auto-rotating background slideshow for the hero section, meant for real
 * photos of volunteers at past events (see public/images/hero/README.md).
 *
 * Falls back to rendering nothing (letting the existing gradient
 * background show through) when no images are configured yet, so the
 * home page never looks broken while photos are still being collected.
 */
export function HeroSlideshow({ images, intervalMs = 6000 }: HeroSlideshowProps) {
  const [activeIndex, setActiveIndex] = useState(0);

  useEffect(() => {
    if (images.length < 2) return;
    const timer = setInterval(() => {
      setActiveIndex((i) => (i + 1) % images.length);
    }, intervalMs);
    return () => clearInterval(timer);
  }, [images.length, intervalMs]);

  if (images.length === 0) {
    return null;
  }

  return (
    <div className="absolute inset-0 overflow-hidden" aria-hidden="true">
      {images.map((src, i) => (
        <Image
          key={src}
          src={src}
          alt=""
          fill
          priority={i === 0}
          sizes="100vw"
          className={cn(
            "object-cover transition-opacity duration-1000 ease-in-out",
            i === activeIndex ? "opacity-100" : "opacity-0",
          )}
        />
      ))}
      {/* Overlay so hero text stays legible over any photo */}
      <div className="absolute inset-0 bg-gradient-to-b from-background/90 via-background/70 to-background" />
    </div>
  );
}
