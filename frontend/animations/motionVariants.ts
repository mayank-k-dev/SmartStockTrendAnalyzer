import type { Variants } from "framer-motion";

/**
 * Framer Motion variants strictly for interactive UI elements (buttons, drawers, badges).
 * Scroll-triggered landing sections use GSAP ScrollTrigger instead to avoid overlapping systems.
 */

export const buttonMotionProps = {
  whileHover: { y: -2, transition: { duration: 0.22, ease: "easeOut" as const } },
  whileTap: { scale: 0.98, transition: { duration: 0.12 } },
};

export const mobileDrawerVariants: Variants = {
  closed: {
    opacity: 0,
    y: -12,
    transition: { duration: 0.2, ease: "easeInOut" },
  },
  open: {
    opacity: 1,
    y: 0,
    transition: { duration: 0.28, ease: [0.22, 1, 0.36, 1] },
  },
};

export const subtleFadeVariants: Variants = {
  hidden: { opacity: 0, y: 12 },
  visible: {
    opacity: 1,
    y: 0,
    transition: { duration: 0.45, ease: [0.22, 1, 0.36, 1] },
  },
};
