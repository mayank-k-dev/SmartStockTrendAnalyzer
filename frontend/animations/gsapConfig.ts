import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";

let registered = false;

export function ensureGsapRegistered(): void {
  if (typeof window !== "undefined" && !registered) {
    gsap.registerPlugin(ScrollTrigger);
    registered = true;
  }
}

export function isReducedMotionPreferred(): boolean {
  if (typeof window === "undefined") return false;
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

/**
 * Configure scroll-triggered staggered reveals and gentle parallax inside a section
 * root element using gsap.context for clean React StrictMode teardown.
 */
export function initSectionAnimations(container: HTMLElement): () => void {
  ensureGsapRegistered();

  if (isReducedMotionPreferred()) {
    const targets = container.querySelectorAll("[data-reveal], [data-stagger]");
    gsap.set(targets, { opacity: 1, y: 0, clearProps: "transform" });
    return () => {};
  }

  const ctx = gsap.context(() => {
    // Individual editorial blocks
    const revealItems = gsap.utils.toArray<HTMLElement>("[data-reveal]", container);
    revealItems.forEach((item) => {
      gsap.fromTo(
        item,
        { opacity: 0, y: 28 },
        {
          opacity: 1,
          y: 0,
          duration: 0.85,
          ease: "power3.out",
          scrollTrigger: {
            trigger: item,
            start: "top 86%",
            once: true,
          },
        }
      );
    });

    // Staggered cards / grid groups
    const staggerGroups = gsap.utils.toArray<HTMLElement>("[data-stagger-group]", container);
    staggerGroups.forEach((group) => {
      const children = group.querySelectorAll("[data-stagger]");
      if (children.length === 0) return;

      gsap.fromTo(
        children,
        { opacity: 0, y: 24 },
        {
          opacity: 1,
          y: 0,
          duration: 0.72,
          stagger: 0.1,
          ease: "power3.out",
          scrollTrigger: {
            trigger: group,
            start: "top 84%",
            once: true,
          },
        }
      );
    });

    // Subtle vertical parallax on atmospheric visual frames
    const parallaxNodes = gsap.utils.toArray<HTMLElement>("[data-parallax]", container);
    parallaxNodes.forEach((node) => {
      const shift = Number(node.dataset.parallax ?? "24");
      gsap.fromTo(
        node,
        { y: -shift },
        {
          y: shift,
          ease: "none",
          scrollTrigger: {
            trigger: node,
            start: "top bottom",
            end: "bottom top",
            scrub: 0.6,
          },
        }
      );
    });
  }, container);

  return () => ctx.revert();
}

export { gsap, ScrollTrigger };
