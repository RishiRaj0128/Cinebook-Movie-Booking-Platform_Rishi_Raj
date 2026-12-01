package com.cinebook;

import com.cinebook.domain.entity.Booking;
import com.cinebook.domain.entity.User;
import com.cinebook.domain.enums.BookingStatus;
import com.cinebook.domain.enums.UserRole;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;

import java.util.UUID;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class SecurityAndValidationRegressionTests {

    @Autowired
    private ObjectMapper objectMapper;

    @Autowired
    private MockMvc mockMvc;

    @Test
    @DisplayName("Booking JSON serialization must never include User.password")
    void bookingSerializationExcludesUserPassword() throws Exception {
        User user = User.builder()
                .id(UUID.randomUUID())
                .email("regression@example.com")
                .password("$2a$10$supersecrethashvalue")
                .fullName("Regression User")
                .role(UserRole.CUSTOMER)
                .build();

        Booking booking = Booking.builder()
                .id(UUID.randomUUID())
                .user(user)
                .status(BookingStatus.CREATED)
                .totalAmount(30000)
                .build();

        String json = objectMapper.writeValueAsString(booking);
        assertFalse(json.contains("\"password\""), "Serialized Booking must not contain a password key");
        assertFalse(json.contains("supersecrethashvalue"), "Serialized Booking must not contain password hash");
        assertTrue(json.contains("regression@example.com"), "Serialized Booking should still include user email");
    }

    @Test
    @DisplayName("GET /api/shows without required query params returns 400 BAD_REQUEST")
    void getShowsWithoutParamsReturnsBadRequest() throws Exception {
        mockMvc.perform(get("/api/shows"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.success").value(false))
                .andExpect(jsonPath("$.error").value("BAD_REQUEST"))
                .andExpect(jsonPath("$.message").value(org.hamcrest.Matchers.containsString("movieId")));
    }
}
