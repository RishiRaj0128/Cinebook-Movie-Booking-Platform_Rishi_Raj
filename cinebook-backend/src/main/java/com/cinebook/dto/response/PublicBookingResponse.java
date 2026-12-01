package com.cinebook.dto.response;

import com.cinebook.domain.enums.BookingStatus;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.time.LocalDateTime;
import java.util.List;
import java.util.UUID;

/**
 * Minimal, privacy-safe booking summary returned by unauthenticated gate verification endpoints.
 * Intentionally excludes user PII (email, phone, user ID, password).
 */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class PublicBookingResponse {
    private UUID id;
    private BookingStatus status;
    private String movieTitle;
    private LocalDateTime showTime;
    private String theater;
    private List<String> seatLabels;
}
