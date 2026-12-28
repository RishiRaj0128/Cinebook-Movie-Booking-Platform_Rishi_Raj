package com.cinebook;

import com.cinebook.domain.entity.Booking;
import com.cinebook.domain.entity.BookingSeat;
import com.cinebook.domain.entity.Movie;
import com.cinebook.domain.entity.Screen;
import com.cinebook.domain.entity.Seat;
import com.cinebook.domain.entity.Show;
import com.cinebook.domain.entity.ShowSeat;
import com.cinebook.domain.entity.Theater;
import com.cinebook.domain.entity.User;
import com.cinebook.domain.enums.BookingStatus;
import com.cinebook.domain.enums.SeatStatus;
import com.cinebook.domain.enums.SeatType;
import com.cinebook.domain.enums.UserRole;
import com.cinebook.domain.repository.BookingRepository;
import com.cinebook.domain.repository.MovieRepository;
import com.cinebook.domain.repository.ScreenRepository;
import com.cinebook.domain.repository.SeatRepository;
import com.cinebook.domain.repository.ShowRepository;
import com.cinebook.domain.repository.ShowSeatRepository;
import com.cinebook.domain.repository.TheaterRepository;
import com.cinebook.domain.repository.UserRepository;
import com.cinebook.service.RecommendationService;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.hamcrest.Matchers;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.List;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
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

    @Autowired
    private UserRepository userRepository;

    @Autowired
    private MovieRepository movieRepository;

    @Autowired
    private TheaterRepository theaterRepository;

    @Autowired
    private ScreenRepository screenRepository;

    @Autowired
    private SeatRepository seatRepository;

    @Autowired
    private ShowRepository showRepository;

    @Autowired
    private ShowSeatRepository showSeatRepository;

    @Autowired
    private BookingRepository bookingRepository;

    @Autowired
    private RecommendationService recommendationService;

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
                .andExpect(jsonPath("$.message").value(Matchers.containsString("movieId")));
    }

    @Test
    @DisplayName("GET /api/bookings/public/{id} returns minimal DTO without owner email, phone, password, or user object")
    void publicBookingEndpointExcludesUserEmailAndPhone() throws Exception {
        User owner = userRepository.save(User.builder()
                .email("private.owner.secret@example.com")
                .password("$2a$10$privateHashShouldNotLeak")
                .fullName("Private Owner")
                .phone("9876501234")
                .role(UserRole.CUSTOMER)
                .build());

        Movie movie = movieRepository.save(Movie.builder()
                .title("Public Gate Test Film")
                .durationMinutes(125)
                .genre("Drama")
                .language("English")
                .releaseDate(LocalDate.of(2026, 12, 1))
                .build());

        Theater theater = theaterRepository.save(Theater.builder()
                .name("Gate Test Multiplex")
                .city("Mumbai")
                .address("1 Test Plaza")
                .build());

        Screen screen = screenRepository.save(Screen.builder()
                .theater(theater)
                .name("Screen 1")
                .totalRows(5)
                .totalColumns(5)
                .build());

        Seat seat = seatRepository.save(Seat.builder()
                .screen(screen)
                .rowLabel("B")
                .seatNumber(7)
                .seatType(SeatType.PREMIUM)
                .build());

        Show show = showRepository.save(Show.builder()
                .movie(movie)
                .screen(screen)
                .startTime(LocalDateTime.of(2026, 12, 15, 19, 30))
                .endTime(LocalDateTime.of(2026, 12, 15, 21, 35))
                .basePrice(25000)
                .build());

        ShowSeat showSeat = showSeatRepository.save(ShowSeat.builder()
                .show(show)
                .seat(seat)
                .price(30000)
                .status(SeatStatus.BOOKED)
                .build());

        Booking booking = Booking.builder()
                .user(owner)
                .show(show)
                .status(BookingStatus.CONFIRMED)
                .totalAmount(30000)
                .build();
        booking.setBookingSeats(List.of(BookingSeat.builder()
                .booking(booking)
                .showSeat(showSeat)
                .build()));
        booking = bookingRepository.save(booking);

        MvcResult result = mockMvc.perform(get("/api/bookings/public/" + booking.getId()))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.success").value(true))
                .andExpect(jsonPath("$.data.id").value(booking.getId().toString()))
                .andExpect(jsonPath("$.data.status").value("CONFIRMED"))
                .andExpect(jsonPath("$.data.movieTitle").value("Public Gate Test Film"))
                .andExpect(jsonPath("$.data.theater").value("Gate Test Multiplex"))
                .andExpect(jsonPath("$.data.seatLabels[0]").value("B7"))
                .andExpect(jsonPath("$.data.user").doesNotExist())
                .andReturn();

        String body = result.getResponse().getContentAsString();
        assertFalse(body.contains("\"email\""), "Public booking response must not contain email key");
        assertFalse(body.contains("\"phone\""), "Public booking response must not contain phone key");
        assertFalse(body.contains("\"password\""), "Public booking response must not contain password key");
        assertFalse(body.contains("\"user\""), "Public booking response must not contain user key");
        assertFalse(body.contains("private.owner.secret@example.com"), "Owner email must not appear");
        assertFalse(body.contains("9876501234"), "Owner phone must not appear");
        assertFalse(body.contains("Private Owner"), "Owner fullName must not appear");
    }

    @Test
    @DisplayName("AI RecommendationService strictly rejects off-topic prompts outside CineBook/movies")
    void aiRecommendationRejectsOffTopicPrompts() {
        assertFalse(recommendationService.isRelevantToCineBook("Write a Python quicksort script"));
        assertFalse(recommendationService.isRelevantToCineBook("Who is the president of USA?"));
        String response = recommendationService.recommendMovies("Write a Python quicksort script");
        assertTrue(response.contains("CineBook AI") && response.contains("cannot answer"),
                "Off-topic prompt must return strict CineBook domain refusal");

        assertTrue(recommendationService.isRelevantToCineBook("Recommend Hindi action movies"));
        assertTrue(recommendationService.isRelevantToCineBook("How does Fair Exchange ticket resale work?"));
    }

    @Test
    @DisplayName("POST /api/ai/chat fallback enforces strict CineBook guardrails and answers platform queries")
    void aiChatFallbackEnforcesDomainGuardrailsAndExplainsFeatures() throws Exception {
        mockMvc.perform(post("/api/ai/chat")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"message\":\"What is the capital of France?\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.success").value(true))
                .andExpect(jsonPath("$.data.content", Matchers.containsString("cannot answer")));

        mockMvc.perform(post("/api/ai/chat")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"message\":\"How does Fair Exchange work?\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.success").value(true))
                .andExpect(jsonPath("$.data.content", Matchers.containsString("Fair Exchange")));
    }

    @Test
    @DisplayName("GET /api/movies excludes unreleased future movies from catalog")
    void moviesEndpointExcludesUnreleasedFutureTitles() throws Exception {
        movieRepository.save(Movie.builder()
                .title("Future Unreleased Blockbuster 2099")
                .description("TBA unreleased test title")
                .durationMinutes(150)
                .genre("Sci-Fi")
                .language("English")
                .releaseDate(LocalDate.now().plusYears(1))
                .isActive(true)
                .build());

        movieRepository.save(Movie.builder()
                .title("Released Cinema Feature Today")
                .description("Released test title")
                .durationMinutes(130)
                .genre("Action")
                .language("English")
                .releaseDate(LocalDate.now().minusDays(2))
                .isActive(true)
                .build());

        MvcResult result = mockMvc.perform(get("/api/movies"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.success").value(true))
                .andReturn();

        String body = result.getResponse().getContentAsString();
        assertFalse(body.contains("Future Unreleased Blockbuster 2099"),
                "GET /api/movies must not return unreleased future movies");
        assertTrue(body.contains("Released Cinema Feature Today"),
                "GET /api/movies should return already-released movies");
    }
}
